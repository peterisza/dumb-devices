"""Minimal transient circuit simulator (modified nodal analysis, backward Euler,
Newton-Raphson with numerical Jacobians for nonlinear elements).

Written because ngspice could not be installed in this environment. Validated
against analytic RC, RLC and diode cases in validate.py.
"""
import numpy as np

VT = 0.025852  # thermal voltage at 300 K


def softexp(x, xmax=40.0):
    """exp(x) with a linear continuation above xmax (Newton safety)."""
    if x < xmax:
        return np.exp(x)
    e = np.exp(xmax)
    return e * (1.0 + (x - xmax))


class Circuit:
    def __init__(self):
        self.nodes = {"0": 0}
        self.els = []
        self.nbr = 0

    def n(self, name):
        if name not in self.nodes:
            self.nodes[name] = len(self.nodes)
        return self.nodes[name]

    def add(self, el):
        el.attach(self)
        self.els.append(el)
        return el

    # convenience constructors -------------------------------------------
    def R(self, a, b, r):
        return self.add(Resistor(self.n(a), self.n(b), r))

    def C(self, a, b, c, v0=0.0):
        return self.add(Capacitor(self.n(a), self.n(b), c, v0))

    def L(self, a, b, l, i0=0.0):
        return self.add(Inductor(self.n(a), self.n(b), l, i0))

    def V(self, a, b, f):
        return self.add(VSource(self.n(a), self.n(b), f))

    def I(self, a, b, f):
        return self.add(ISource(self.n(a), self.n(b), f))


class Element:
    nonlinear = False
    nb = 0

    def attach(self, ckt):
        self.ckt = ckt
        if self.nb:
            self.br = ckt.nbr
            ckt.nbr += self.nb

    def init_state(self, x):
        pass

    def accept(self, x, t, dt):
        """Called after a converged step (update histories / event logic)."""
        pass


class Resistor(Element):
    def __init__(self, a, b, r):
        self.a, self.b, self.g = a, b, 1.0 / r

    def stamp(self, A, rhs, x, ctx):
        stamp_g(A, self.a, self.b, self.g)


class Capacitor(Element):
    def __init__(self, a, b, c, v0=0.0):
        self.a, self.b, self.c, self.v = a, b, c, v0

    def init_state(self, x):
        self.v = x[self.a] - x[self.b]

    def stamp(self, A, rhs, x, ctx):
        g = self.c / ctx.dt
        stamp_g(A, self.a, self.b, g)
        stamp_i(rhs, self.a, self.b, -g * self.v)

    def accept(self, x, t, dt):
        self.v = x[self.a] - x[self.b]


class Inductor(Element):
    nb = 1

    def __init__(self, a, b, l, i0=0.0):
        self.a, self.b, self.l, self.i = a, b, l, i0

    def init_state(self, x):
        self.i = x[self.kk]

    def stamp(self, A, rhs, x, ctx):
        k = self.kk
        a, b = self.a, self.b
        if a:
            A[a, k] += 1
            A[k, a] += 1
        if b:
            A[b, k] -= 1
            A[k, b] -= 1
        A[k, k] -= self.l / ctx.dt
        rhs[k] -= self.l / ctx.dt * self.i

    def accept(self, x, t, dt):
        self.i = x[self.kk]


class VSource(Element):
    nb = 1

    def __init__(self, a, b, f):
        self.a, self.b = a, b
        self.f = f if callable(f) else (lambda t, v=f: v)

    def stamp(self, A, rhs, x, ctx):
        k = self.kk
        a, b = self.a, self.b
        if a:
            A[a, k] += 1
            A[k, a] += 1
        if b:
            A[b, k] -= 1
            A[k, b] -= 1
        rhs[k] += self.f(ctx.t)


class ISource(Element):
    """Current f(t) flowing from a through the source to b (i.e. leaving node a)."""

    def __init__(self, a, b, f):
        self.a, self.b = a, b
        self.f = f if callable(f) else (lambda t, v=f: v)

    def stamp(self, A, rhs, x, ctx):
        stamp_i(rhs, self.a, self.b, self.f(ctx.t))


class NL(Element):
    """Generic nonlinear element. Subclasses implement currents(v) -> array of
    currents LEAVING each terminal node (must sum to zero)."""
    nonlinear = True

    def __init__(self, terms):
        self.t = list(terms)

    def stamp(self, A, rhs, x, ctx):
        v0 = np.array([x[n] for n in self.t])
        i0 = np.asarray(self.currents(v0, ctx), dtype=float)
        m = len(self.t)
        J = np.zeros((m, m))
        for j in range(m):
            h = 1e-6 * max(1.0, abs(v0[j]))
            vp = v0.copy()
            vp[j] += h
            J[:, j] = (np.asarray(self.currents(vp, ctx), dtype=float) - i0) / h
        ieq = i0 - J @ v0
        for r, nr in enumerate(self.t):
            if nr == 0:
                continue
            rhs[nr] -= ieq[r]
            for c, nc in enumerate(self.t):
                if nc == 0:
                    continue
                A[nr, nc] += J[r, c]


def stamp_g(A, a, b, g):
    if a:
        A[a, a] += g
    if b:
        A[b, b] += g
    if a and b:
        A[a, b] -= g
        A[b, a] -= g


def stamp_i(rhs, a, b, i):
    """Current i leaving node a, entering node b (through the element)."""
    if a:
        rhs[a] -= i
    if b:
        rhs[b] += i


# --------------------------------------------------------------------------
# Device models
# --------------------------------------------------------------------------
class Diode(NL):
    """Junction diode a->k, Shockley with emission n, plus optional reverse
    breakdown (bv, nbv). Series resistance must be added as a Resistor."""

    def __init__(self, a, k, Is=1e-14, n=1.0, bv=None, ibv=1e-3, nbv=1.0):
        super().__init__([a, k])
        self.Is, self.nvt, self.bv, self.ibv, self.nbvt = Is, n * VT, bv, ibv, nbv * VT

    def i(self, v):
        i = self.Is * (softexp(v / self.nvt) - 1.0)
        if self.bv is not None:
            i -= self.ibv * softexp((-v - self.bv) / self.nbvt)
        return i

    def currents(self, v, ctx):
        i = self.i(v[0] - v[1])
        return [i, -i]


class SymClamp(NL):
    """Bidirectional TVS core: i = sign(v)*Is*exp((|v|-Vbr)/(n Vt)).
    Dynamic resistance is added externally as a series Resistor."""

    def __init__(self, a, b, vbr, Is=1e-3, n=1.5):
        super().__init__([a, b])
        self.vbr, self.Is, self.nvt = vbr, Is, n * VT

    def currents(self, v, ctx):
        u = v[0] - v[1]
        i = np.sign(u) * self.Is * (softexp((abs(u) - self.vbr) / self.nvt) - softexp(-self.vbr / self.nvt))
        return [i, -i]


class Mosfet(NL):
    """N-channel switch model. Linear region set by Rds(Vgs) = 1/(beta*Vov),
    saturation by Isat = ksat*Vov^2, blended smoothly:
        I = Ilin*Isat/(Ilin+Isat) (forward), symmetric for Vds<0.
    Body diode added separately. Terminals: d, g, s."""

    def __init__(self, d, g, s, vth, beta, ksat, gmin=1e-9):
        super().__init__([d, g, s])
        self.vth, self.beta, self.ksat, self.gmin = vth, beta, ksat, gmin

    def ids(self, vgs, vds):
        sgn = 1.0
        if vds < 0:  # source/drain swap for the channel
            vgs = vgs - vds
            vds = -vds
            sgn = -1.0
        vov = vgs - self.vth
        # smooth overdrive (subthreshold tail negligible)
        s = 0.05
        vov = s * np.log1p(np.exp(min(vov / s, 50.0))) if vov < 2.5 else vov
        ilin = self.beta * vov * vds
        isat = self.ksat * vov * vov
        i = ilin * isat / (ilin + isat + 1e-30) if ilin > 0 else 0.0
        return sgn * (i + self.gmin * vds)

    def currents(self, v, ctx):
        d, g, s = v
        i = self.ids(g - s, d - s)
        return [i, 0.0, -i]


class Switch(NL):
    """Ideal-ish controlled switch: conductance gon/goff by a boolean attribute."""

    def __init__(self, a, b, ron, roff=1e9):
        super().__init__([a, b])
        self.gon, self.goff, self.on = 1 / ron, 1 / roff, False

    def currents(self, v, ctx):
        g = self.gon if self.on else self.goff
        i = g * (v[0] - v[1])
        return [i, -i]


# --------------------------------------------------------------------------
# Solver
# --------------------------------------------------------------------------
class Ctx:
    pass


class Sim:
    def __init__(self, ckt):
        self.ckt = ckt
        nn = len(ckt.nodes)
        self.N = nn + ckt.nbr  # index 0 = ground (kept, then removed)
        off = nn
        for el in ckt.els:
            if el.nb:
                el.kk = off + el.br
        self.nl = [e for e in ckt.els if e.nonlinear]
        self.vstep = 25.0

    def solve_step(self, x, t, dt, maxit=200, tol=1e-7):
        ctx = Ctx()
        ctx.t, ctx.dt = t, dt
        xi = x.copy()
        for it in range(maxit):
            A = np.zeros((self.N, self.N))
            rhs = np.zeros(self.N)
            for el in self.ckt.els:
                el.stamp(A, rhs, xi, ctx)
            A[0, :] = 0
            A[:, 0] = 0
            A[0, 0] = 1
            rhs[0] = 0
            A += np.eye(self.N) * 1e-12  # tiny gmin everywhere
            A[0, 0] = 1
            try:
                xn = np.linalg.solve(A, rhs)
            except np.linalg.LinAlgError:
                return None, it
            dx = xn - xi
            # damping on node voltages for nonlinear circuits
            nn = len(self.ckt.nodes)
            dv = np.max(np.abs(dx[1:nn])) if nn > 1 else 0
            if self.nl and dv > self.vstep:
                xn = xi + dx * (self.vstep / dv)
            if np.max(np.abs(xn - xi)) < tol * (1 + np.max(np.abs(xn))):
                return xn, it
            xi = xn
        return None, maxit

    def run(self, tstop, dt, x0=None, dtfun=None, probes=None, dc=True, tstart=0.0, post_dc=None):
        """dtfun(t) -> preferred step. probes: dict name -> function(x, sim) -> value."""
        x = np.zeros(self.N) if x0 is None else x0.copy()
        if dc:
            x = self.dc(x)
        if post_dc:
            x = post_dc(x)
        for el in self.ckt.els:
            el.init_state(x)
        t = tstart
        out = {"t": [t]}
        probes = probes or {}
        for k, f in probes.items():
            out[k] = [f(x, self)]
        while t < tstop - 1e-15:
            h = dtfun(t) if dtfun else dt
            h = min(h, tstop - t)
            for _ in range(30):
                xn, it = self.solve_step(x, t + h, h)
                if xn is not None:
                    break
                h /= 4
            if xn is None:
                raise RuntimeError(f"no convergence at t={t}")
            t += h
            x = xn
            for el in self.ckt.els:
                el.accept(x, t, h)
            out["t"].append(t)
            for k, f in probes.items():
                out[k].append(f(x, self))
        for k in out:
            out[k] = np.array(out[k])
        self.x = x
        return out

    def dc(self, x, steps=60):
        """DC operating point by pseudo-transient (capacitors open-ish via big dt)."""
        for el in self.ckt.els:
            el.init_state(x)
        h = 1e-3
        for _ in range(steps):
            xn, it = self.solve_step(x, 0.0, h)
            if xn is None:
                h /= 2
                continue
            x = xn
            for el in self.ckt.els:
                if isinstance(el, (Capacitor, Inductor)):
                    el.accept(x, 0.0, h)
        return x

    # helpers -------------------------------------------------------------
    def v(self, name):
        n = self.ckt.nodes[name]
        return lambda x, s, n=n: x[n]

    def i(self, el):
        return lambda x, s, k=el.kk: x[k]
