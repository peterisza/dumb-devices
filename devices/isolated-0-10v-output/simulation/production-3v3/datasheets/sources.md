# Simulation source documents

Downloaded on 5 December 2026. The manufacturers' documents are not copied into this repository. Use the source links below.

| Component | Local document | Source and relevant section |
| --- | --- | --- |
| Legendsemi LHR4033DFGR, C42459135 | LHR40XX | [Legendsemi Rev. A datasheet for C42459135](https://atta.szlcsc.com/upload/public/pdf/source/20250313/19F62FF69EC68CDEF147113E45D77230.pdf), pp. 5, 7–8 for accuracy, transients and capacitance. |
| Chipanalog CA-IS3721CLS | CA-IS372xC | [Chipanalog Rev. 1.02](https://e.chipanalog.com/Public/Uploads/uploadfile/files/20250206/CAIS372xCdatasheetVersion1.02en20241217.pdf), §§ 7.3, 7.8–7.10 and 10 for rail limits, logic outputs, load current, timing and bypassing. |
| TI LM358BA | LM358BA | [TI Rev. AB](https://www.ti.com/lit/gpn/LM358BA), use the LM358BA electrical tables. |
| TI LM358BA PSpice model | SLOM475C.zip, extracted library | [TI SLOM475C](https://www.ti.com/lit/zip/SLOM475), extract `fixed_models/lmx58ba_lm2904ba.lib`, whose header identifies library Rev. B. Pin order is `IN+ IN- VCC VEE OUT`. The model represents typical behavior. |
| LORY LR8352A-T50, C51949441 | LR8352 | [LORY December 2024 Rev. A](https://atta.szlcsc.com/upload/public/pdf/source/20260630/45E131FA5714D91BA8B2F1360C809292.pdf), listed for [the exact 5 V part](https://item.szlcsc.com/54671469.html). Use the 5 V option's test conditions. |
| R+O DSK110, C22466354 | DSK110 | [R+O family datasheet](https://atta.szlcsc.com/upload/public/pdf/source/20250624/B3F800B1B0718208FCCE9FD2E5CA0216.pdf), DSK110 electrical limits and curves. |
| JSCJ 1N4148WS, C2128 | 1N4148WS | [JSCJ datasheet](https://atta.szlcsc.com/upload/public/pdf/source/20140809/1457707208178.pdf), 1N4148WS electrical limits and curves. |
| PAKER 5.0SMDJ30CA, C23066847 | 5.0SMDJ30CA | February 2018 Rev. 1, [JLCPCB datasheet download](https://jlcpcb.com/partdetail/PAKER-50SMDJ30CA/C23066847). The 30 V bidirectional part clamps at up to 48.4 V at 103 A for a 10/1000 µs pulse. |
| PAKER SMBJ30CA, C3012522 | SMBJ30CA | February 2018 Rev. 1, [JLCPCB datasheet download](https://jlcpcb.com/partdetail/PAKER-SMBJ30CA/C3012522). The 30 V bidirectional part clamps at up to 48.4 V at 12.4 A for a 10/1000 µs pulse. |
| PANJIT BAS116 and BAV199 | BAS116 and BAV199 | [PANJIT family datasheet](https://atta.szlcsc.com/upload/public/pdf/source/20190712/C313131_6F5AF97297039B880F89B15C75AE00FB.pdf), low-leakage clamp candidates. Use the individual part's diode routing. |
| PANJIT BAS40 | BAS40 | [PANJIT BAS40 family datasheet](https://www.panjit.com.tw/upload/datasheet/BAS40_SERIES.pdf), Schottky clamp candidate. |
| UMW SN74LVC1G3157DBVR, C3040658 | SN74LVC1G3157 | [UMW August 2025 datasheet](https://atta.szlcsc.com/upload/public/pdf/source/20251224/048D333A259BEF254686B64975685B82.pdf), alternate circuit that switches the reference independently. |

## Reference load-step plots

Legendsemi tested the 2.5 V LHR4025 with 1 µF on its output. Figures 10 and 11 show AC-coupled output traces at 200 µs per division. Approximate readings from the images are:

| Applied step | Output scale | Short edge excursions | Subsequent recovery |
| --- | ---: | --- | --- |
| 1 mA, Figure 10 | 10 mV/div | Roughly ±20 mV, with a narrow negative excursion of about 28 mV | The smooth tail begins around ±5–7 mV and approaches baseline in about 1 ms. |
| 10 mA, Figure 11 | 50 mV/div | Roughly +110 mV and −120 mV | The smooth tail begins around ±45–50 mV and approaches baseline in about 1 ms. |

The 3.3 V variant, production layout, and intended isolator load require separate validation. The 10 mA DC rating and these typical traces supply different information.

## TVS pulse ratings

Page 3, figures 1 and 2 of each PAKER datasheet show the approximate peak power for a single pulse. The pulse width corresponds to the time at which the current falls to half its peak.

| TVS | 20 µs at 25 °C | 40 µs at 25 °C | 20 µs at 85 °C | 40 µs at 85 °C |
| --- | ---: | ---: | ---: | ---: |
| 5.0SMDJ30CA | 25 kW | 18.5 kW | 13 kW | 9.6 kW |
| SMBJ30CA | 3.5 kW | 2.6 kW | 1.8 kW | 1.35 kW |

The 85 °C column uses the 52% derating read from the curves. The 5.0SMDJ plot labels ambient temperature and the SMBJ plot labels initial junction temperature. These chart readings are screening estimates for the datasheet pulse shapes. IEC combination-wave stress requires checking the current and voltage waveforms for the specific port network.

## Transient method references

- [IEC 61000-4-2:2025](https://webstore.iec.ch/en/publication/68954) defines equipment-level ESD waveforms, test levels and test setup.
- [IEC 61000-4-5:2014+A1:2017](https://webstore.iec.ch/en/publication/61166) defines surge waveforms, generators and coupling arrangements.
- The saved public TI SLVAFR3 application brief describes TVS behavior during ESD, EFT and surge. [TI source](https://www.ti.com/lit/pdf/slvafr3)
