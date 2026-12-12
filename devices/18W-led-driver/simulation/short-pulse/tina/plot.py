"""Draw the 24 V matched-waveform calibration, using replay.py for both local runs."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from replay import HERE, reference, simulate


def draw(ti, base, fit, destination):
    ink, muted = '#132e46', '#456277'
    plt.rcParams.update({'text.color': ink, 'axes.labelcolor': muted, 'font.size': 10,
                         'xtick.color': muted, 'ytick.color': muted})
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.35))
    fig.subplots_adjust(left=.058, right=.985, bottom=.225, top=.7, wspace=.25)
    fig.text(.058, .902, '18 W LED driver   /   TPS26600 reverse surge', weight='bold', size=17)
    fig.text(.058, .834, 'Calibration at 24 V   ·   lamp off   ·   −500 V through 2 Ω   ·   25 °C TVS sample fit   ·   identical input waveform', color=muted)
    specs = [('Output voltage', 1, (0, 3), (16, 34)),
             ('Output relative to RTN', 6, (3, 14), (58, 62.6)),
             ('Input relative to RTN', 5, (2, 20), (-.8, .2))]
    for ax, (title, column, xlim, ylim) in zip(axes, specs):
        ax.set_title(title+'  (V)', loc='left', weight='bold', size=11, pad=10)
        ax.set(xlim=xlim, ylim=ylim, xlabel='Time after surge starts (µs)')
        ax.grid(axis='y', color='#dbe4eb', lw=.7)
        for edge in ax.spines.values():
            edge.set_visible(False)
        ax.tick_params(length=0, pad=5)
        for trace, color, label, style, width in [(base,'#bc7320','Original ngspice','-',1.8),
                                                 (ti,ink,'TI transient model','-',3.1),
                                                 (fit,'#1ab4a1','Revised ngspice','--',2.2)]:
            ax.plot(trace[0],trace[1][column], color=color, label=label, ls=style, lw=width)
        if column in (5, 6):
            limit, caption = (62, '62 V maximum') if column==6 else (-.3, '−0.30 V minimum')
            ax.axhline(limit, color='#aa2948', lw=1.1, ls=':')
            ax.text(xlim[0]+.3,limit+.036*(ylim[1]-ylim[0]),caption, color='#aa2948',size=9)
    fig.legend(*axes[0].get_legend_handles_labels(), loc='lower center', bbox_to_anchor=(.5,.008),
               frameon=False, ncol=3, handlelength=3)
    fig.savefig(destination,dpi=155)
    plt.close(fig)


if __name__ == '__main__':
    draw(reference('ti24'), simulate('ti24', False, 10), simulate('ti24', True, 10),
         HERE / 'comparison.png')
