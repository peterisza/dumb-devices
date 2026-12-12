"""Fit the TPS26600 reverse edge using the 24 V, lamps-off TI trace only."""
from bisect import bisect_left
import csv
from math import sqrt, tanh
from pathlib import Path
from statistics import median


def interpolate(data, t, column):
    i = bisect_left(data, [t])
    if i == 0:
        return data[0][column]
    if i >= len(data):
        return data[-1][column]
    a, b = data[i-1:i+1]
    return a[column] + (b[column]-a[column])*(t-a[0])/(b[0]-a[0])


def samples(ti):
    # Units µs, µF, µH, Ω. Invert 80 mΩ + 15 nH + 100 µF in parallel
    # with 350 nF. The fixed grid avoids weighting solver-dense turnoff.
    r, l, c, cp = .080, .015, 100, .35
    h = .0005
    v = prev = interpolate(ti, 0, 2)
    i = 0.
    for n in range(1,2020):
        t = n*h
        out = interpolate(ti,t,2)
        vi = interpolate(ti,t,1)
        ix = (out+prev-2*v+(2*l/h-r-h/2/c)*i)/(2*l/h+r+h/2/c)
        v += h*(i+ix)/2/c
        i = ix
        if n%4 == 1:
            yield t, out-vi, -i-cp*(out-prev)/h
        prev = out


def optimize(f, start):
    # Small, unconstrained Nelder-Mead fit. Initial values use V and A.
    points = [start]+[[x*(1.1 if i==j else 1.) for i,x in enumerate(start)]
                      for j in range(len(start))]
    z = [(f(*x),x) for x in points]
    for _ in range(150):
        z.sort()
        center = [sum(a)/len(start) for a in zip(*(x for _,x in z[:-1]))]
        def step(k):
            x = [c+k*(c-a) for c,a in zip(center,z[-1][1])]
            return f(*x),x
        trial = step(1.)
        if trial < z[0]:
            z[-1] = min(trial,step(2.))
        elif trial < z[-2]:
            z[-1] = trial
        else:
            c = step(.5 if trial<z[-1] else -.5)
            if c < z[-1]:
                z[-1] = c
            else:
                z = [z[0]]+[(f(*x),x) for x in [[(a+b)/2 for a,b in zip(z[0][1],q)]
                                                for _,q in z[1:]]]
    return min(z)[1]


def law(d,s,u,z):
    return s*tanh(d/(u+(.15*s-u)/(1+max(0,d)/z)))


def rms(values):
    return sqrt(sum(v*v for v in values)/len(values))



def main():
    with Path(__file__).with_name('ti24.csv').open() as fp:
        rows = list(csv.DictReader(fp))
    ti = [[(float(x['time_s'])-.02)*1e6, float(x['IN_V']), float(x['OUT_V'])]
          for x in rows]
    assert ti[-1][0]>1.014 and ti[0][0]<0
    print(f'TI OUT {min(x[2] for x in ti):.6f}…{max(x[2] for x in ti):.6f} V '
          f'through {ti[-1][0]:.6f} µs')
    # Extrapolate slew just after opening and determine comparator crossing.
    a,b = next((a,b) for a,b in zip(ti,ti[1:]) if a[2]-a[1]<=.01<b[2]-b[1])
    cross = a[0]+(.01-a[2]+a[1])*(b[0]-a[0])/(b[2]-b[1]-a[2]+a[1])
    i = next(i for i in range(len(ti)-1) if ti[i][0]>.8 and
             (ti[i+1][2]-ti[i][2])/(ti[i+1][0]-ti[i][0])>50.)
    a,b,c = ti[i],ti[i+1],ti[i+4]
    off = b[0]-(b[2]-a[2])*(c[0]-b[0])/(c[2]-b[2])
    print(f'Cross {cross:.7f} µs, extrapolated open {off:.7f} µs, '
          f'effective delay {(off-cross)*1000:.3f} ns')
    points = list(samples(ti))
    weighted = points+2*points[-45:]
    fn = lambda *p: rms([law(d,*p)-i for _,d,i in weighted])
    fit = optimize(fn,[53.,3.2,.56])
    print('3x weight on final 90 ns, fitted Imax, Vsat, Vk',fit)
    for name,p in [('fitted',fit),('rounded',(52.5,3.,.62))]:
        print(f'{name} unweighted rms Irev {rms([law(d,*p)-i for _,d,i in points]):.6f} A')

    plateau = [-float(x['IN_RTN_V']) for x, (t, *_) in zip(rows, ti) if 5 <= t <= 15]
    rising = [float(x['IN_RTN_V']) for x, (t, *_) in zip(rows, ti) if 22 <= t <= 22.6]
    slope = (interpolate(ti_rtn(rows), 21.7, 1)-interpolate(ti_rtn(rows), 21.5, 1))/.2
    print(f'RTN offset {median(plateau):.5f} V, rising lag {median(rising):.4f} V, '
          f'initial recovery {slope:.3f} V/µs')


def ti_rtn(rows):
    return [[(float(x['time_s'])-.02)*1e6, float(x['RTN_V'])] for x in rows]


if __name__ == '__main__':
    main()
