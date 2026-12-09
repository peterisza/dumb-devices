"""Part ratings used by the limit checks.

Every entry carries its source. 'ds' = manufacturer datasheet read for this
package (link in SOURCES), 'notes' = value recorded in the project design notes
from an earlier datasheet reading, 'est' = estimate (flagged in the reports).
"""

SOURCES = {
    'TLP175A': 'Toshiba TLP175A datasheet (2023-05-25), via Mouser',
    'GAQY212GSX': 'SUPSiC GAQY212GSX datasheet Rev 1 (Dec 2016), LCSC C19271988',
    'AT8236': 'Zhongkewei AT8236 datasheet, LCSC C5199892',
    'HL2310A': 'Hongjiacheng datasheet Rev 2.1 (VDS 60 V, VGS +/-20 V, IDM 10 A, Tj 150 degC, 100 us SOA)',
    'HL2309': 'JLCPCB part page C28646263',
    '466': 'Littelfuse 466 series datasheet (Farnell copy)',
    'TPS26600': 'TI TPS2660x datasheet SLVSDG2G (as recorded in project notes, 1 Nov 2026)',
}

# kind: what the checker does with the part.
#   fet: vds_max, vgs_max, idm (pulse), eas (single-pulse avalanche, J) optional
#   diode: vrrm, ifsm (A, short pulse), if_avg
#   tvs: vrwm, ppk_1000us (W, 10/1000 us), vc_ipp
#   cap: vrated
#   fuse: r (ohm), i2t_melt (A^2 s)
#   ptc: vmax, imax, r_min, r_max
#   ic: per-pin abs max windows, see PIN_LIMITS
PARTS = {
    'AONR62818': dict(kind='fet', vds_max=80, vgs_max=20, idm=175, eas=0.088, src='notes'),
    'AON7264E':  dict(kind='fet', vds_max=60, vgs_max=20, idm=80, eas=0.043, vspike=72, vspike_t=10e-6, src='AOS datasheet Rev 2.1 (VDS 60 V, VDS spike 72 V for 10 us, VGS +/-20 V, IDM 80 A, EAS 43 mJ)'),
    'HL2310A':   dict(kind='fet', vds_max=60, vgs_max=20, idm=10, src='ds'),
    'HL2309':    dict(kind='fet', vds_max=60, vgs_max=20, idm=5, src='ds (IDM est.)'),
    'DSK110':    dict(kind='diode', vrrm=100, ifsm=25, t_ifsm=8.3e-3, src='notes (user datasheet)'),
    '1N4148WS T4': dict(kind='diode', vrrm=100, ifsm=2.0, t_ifsm=1e-6, src='JSCJ C2128, 100 V peak reverse at 25 C, forward surge estimate'),
    '1N4148WS':  dict(kind='diode', vrrm=100, ifsm=2.0, t_ifsm=1e-6, src='JSCJ C2128, 100 V peak reverse at 25 C, forward surge estimate'),
    'SS56':      dict(kind='diode', vrrm=60, ifsm=120, t_ifsm=8.3e-3, src='SS56 class, 60 V 5 A; IFSM 120 A typical for the class (Hongjiacheng C18199169 value not checked)'),
    'SS56MAX':   dict(kind='diode', vrrm=60, ifsm=120, t_ifsm=8.3e-3, src='SS56 at maximum forward voltage; same ratings'),
    'SS54':      dict(kind='diode', vrrm=40, ifsm=150, t_ifsm=8.3e-3, src='est (generic 5 A SMC Schottky)'),
    'SS14':      dict(kind='diode', vrrm=40, ifsm=30, t_ifsm=8.3e-3, src='est (typical SS14: 30 A, 8.3 ms)'),
    'SM4007PL':  dict(kind='diode', vrrm=1000, ifsm=30, t_ifsm=8.3e-3, src='est (typical)'),
    'BZT52C9V1S': dict(kind='diode', vrrm=0, ifsm=1.0, t_ifsm=8.3e-3, src='est'),
    '5.0SMDJ28CA': dict(kind='tvs', vrwm=28, ppk_1000us=5000, src='notes'),
    'SMAJ26CA':  dict(kind='tvs', vrwm=26, ppk_1000us=400, src='notes'),
    'SMAJ33CA':  dict(kind='tvs', vrwm=33, ppk_1000us=400, src='hongjiacheng SMAJ33CA, JLCPCB C19077549 (400 W 10/1000 us, V_C 53.3 V at 7.5 A)'),
    'SMBJ26CA':  dict(kind='tvs', vrwm=26, ppk_1000us=600, src='est (SMBJ series 600 W)'),
    'SMBJ28CA':  dict(kind='tvs', vrwm=28, ppk_1000us=600, src='est (SMBJ series 600 W)'),
    '1206T 3A63V': dict(kind='fuse', r=0.047, i2t_melt=1.5, src='Hongda 1206T 3 A, C46628515, nominal melting integral'),
    '1206T3A63V': dict(kind='fuse', r=0.025, i2t_melt=2.33, src='notes (Walter 1206T table)'),
    '04661.25NRHF': dict(kind='fuse', r=0.057, i2t_melt=0.064, src='466'),
    '0466.750NRHF': dict(kind='fuse', r=0.106, i2t_melt=0.0276, src='466'),
    'BSMD0603C-0250T': dict(kind='fuse', r=3.028, i2t_melt=0.00046, src='BHFUSE BSMD0603CT time-lag datasheet: typical cold resistance 3.028 ohm, typical pre-arcing I2t 0.00046 A2s at 10 In'),
    '0603L005/48AR': dict(kind='ptc', vmax=48, imax=None, r_min=3.8, r_max=30, src='notes (Imax not found)'),
    'MMBT3904-C20526': dict(kind='bjt', vce_max=40, ic_max=0.2, src='est (MMBT3904 family)'),
    'MMBT5401':  dict(kind='bjt', vce_max=150, ic_max=0.6, src='est (MMBT5401 family)'),
    'BCP53-16':  dict(kind='bjt', vce_max=80, ic_max=1.5, src='est (BCP53 family, ICM)'),
    'TLP175A':   dict(kind='photorelay', voff=60, ion=0.1, ionp=0.3, if_max=0.03, src='TLP175A',
                     ionp_note='limit = 300 mA pulse (100 ms, 1/10); continuous 100 mA'),
    'GAQY212GSX': dict(kind='photorelay', voff=60, ion=1.0, ionp=2.0, if_max=0.05, src='GAQY212GSX',
                       ionp_note='limit = 2 A peak (100 ms, single pulse); continuous 1 A'),
}

# capacitor voltage ratings by schematic value text
def cap_rating(value):
    v = value.upper()
    for tag, r in (('50V', 50), ('25V', 25), ('16V', 16), ('10V', 10)):
        if tag in v:
            return r
    if 'LKMD0901H101MF' in v or 'ERS1HM331' in v or 'GRM21BR61H106' in v:
        return 50
    return None  # unknown; reported, not judged

# IC pin windows (abs max), relative to the IC's own ground
PIN_LIMITS = {
    'TPS26600PWPR': dict(in_gnd=(-60, 62), in_out=(-60, 62), in_out_10ms_25C=(-70, 70),
                         out_gnd=(-0.3, 62), src='TPS26600'),
    'LR8352A-T50': dict(vin=(-0.3, 50), src='LR8352 datasheet Dec-2024 REV.A (50 V abs max); negative input not specified, -0.3 V assumed'),
    'MST5633BTE': dict(vin=(-0.3, 80), src='Milestone MST56XXB, C525415, absolute maximum VIN, 60 V operating'),
    'JTD75U33S': dict(vin=(-0.3, 66), src='75Uxx series datasheet (LCSC C42443409): VIN abs max -0.3...66 V, 60 V operating'),
    'PY32F003F18P6TR': dict(vdd=(-0.3, 6.25), io=(-0.3, 'VDD+0.3'), src='PY32F003 datasheet Rev 1.7: VCC -0.3...6.25 V (Table 5-1), I/O -0.3...VCC+0.3 V, ESD HBM 6 kV, latch-up 200 mA'),
    'PY32F002BF15P6TR': dict(vdd=(-0.3, 6.0), io=(-0.3, 'VDD+0.3'), src='est (PY32F002B datasheet family values)'),
    'LM393DR2G': dict(vcc=(-0.3, 36), inp=(-0.3, 36), src='est (LM393 family)'),
    'CA-IS3721CLS': dict(vdd=(-0.5, 6.0), vin=(-0.5, 'VDD+0.5'), src='notes'),
    'AT8236': dict(vm=(-0.3, 40), isen=(-0.3, 0.5), iout_peak=6, src='AT8236'),
}
