"""Instrument blocks of the laboratory's Stoe STADI-P, for the TOPAS export.

The blocks are the laboratory's own, calibrated on NIST SRM 640d (Cu) and LaB6
SRM 660c (Mo, Ag), and are read here from the TOPAS LCCEM extension (version
1.3.4, lccem_instrument_blocks.json) without change: each one is the text of the
fundamental-parameters part of an .inp (monochromator angle, goniometer radius,
axial lengths, 2theta scale, and the film or capillary absorption). Which block
a data file gets is read from its name, as the extension does:

    film:       ..._fe_fe, ..._fe_fl, ..._fl_fe, ..._fl_fl     <holder mask>_<detector mask>
    film (Ag):  ..._fe_1d, ..._fl_4d                            holder mask only
    capillary:  ..._capill05mm_fe, ..._capill02mm_fl            detector mask; 05 = 0.5 mm
    capillary (Ag): ..._capill05mm_1d, ..._capill05mm_4d        no detector mask

FE is a 3 mm mask and FL an 8 mm one. A name without masks gets the routine
block (FE holder, FL detector) and the export says so.

The blocks call four macros that the laboratory keeps in lccem_stadip.inc
(Rowles & Buckley 2017, J. Appl. Cryst. 50, 240-251; Coelho & Rowles 2017,
J. Appl. Cryst. 50, 1331-1340). A file exported from here must run where that
include is absent, so the macros are written into it under an LCCEM_ prefix,
which can never collide with a copy that is installed.
"""
import json
import re

BLOCKS = json.loads(r"""{
 "cu": {
  "trans": {
   "riet": {
    "default": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 1.92           ' holder mask: 3 mm 1.92 | 8 mm 4.69\n\treceiving_slit_length 7.86   ' detector mask: 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\nFilm_Absorption(mut, 1.5)        ' absorption ACTIVE: mu*t refined (keep beq fixed: they are correlated); off = Film_Absorption(!mut, 0)\n",
    "fe_fe": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 1.92           ' holder mask FE (3 mm), from the file name; 3 mm 1.92 | 8 mm 4.69\n\treceiving_slit_length 5.07   ' detector mask FE (3 mm), from the file name; 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\nFilm_Absorption(mut, 1.5)        ' absorption ACTIVE: mu*t refined (keep beq fixed: they are correlated); off = Film_Absorption(!mut, 0)\n",
    "fe_fl": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 1.92           ' holder mask FE (3 mm), from the file name; 3 mm 1.92 | 8 mm 4.69\n\treceiving_slit_length 7.86   ' detector mask FL (8 mm), from the file name; 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\nFilm_Absorption(mut, 1.5)        ' absorption ACTIVE: mu*t refined (keep beq fixed: they are correlated); off = Film_Absorption(!mut, 0)\n",
    "fl_fe": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 4.69           ' holder mask FL (8 mm), from the file name; 3 mm 1.92 | 8 mm 4.69\n\treceiving_slit_length 5.07   ' detector mask FE (3 mm), from the file name; 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\nFilm_Absorption(mut, 1.5)        ' absorption ACTIVE: mu*t refined (keep beq fixed: they are correlated); off = Film_Absorption(!mut, 0)\n",
    "fl_fl": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 4.69           ' holder mask FL (8 mm), from the file name; 3 mm 1.92 | 8 mm 4.69\n\treceiving_slit_length 7.86   ' detector mask FL (8 mm), from the file name; 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\nFilm_Absorption(mut, 1.5)        ' absorption ACTIVE: mu*t refined (keep beq fixed: they are correlated); off = Film_Absorption(!mut, 0)\n"
   },
   "pkfit": {
    "default": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 1.92           ' holder mask: 3 mm 1.92 | 8 mm 4.69\n\treceiving_slit_length 7.86   ' detector mask: 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\n",
    "fe_fe": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 1.92           ' holder mask FE (3 mm), from the file name; 3 mm 1.92 | 8 mm 4.69\n\treceiving_slit_length 5.07   ' detector mask FE (3 mm), from the file name; 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\n",
    "fe_fl": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 1.92           ' holder mask FE (3 mm), from the file name; 3 mm 1.92 | 8 mm 4.69\n\treceiving_slit_length 7.86   ' detector mask FL (8 mm), from the file name; 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\n",
    "fl_fe": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 4.69           ' holder mask FL (8 mm), from the file name; 3 mm 1.92 | 8 mm 4.69\n\treceiving_slit_length 5.07   ' detector mask FE (3 mm), from the file name; 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\n",
    "fl_fl": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 4.69           ' holder mask FL (8 mm), from the file name; 3 mm 1.92 | 8 mm 4.69\n\treceiving_slit_length 7.86   ' detector mask FL (8 mm), from the file name; 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\n"
   }
  },
  "cap": {
   "riet": {
    "default": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | capillary ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 5.70   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 7.86   ' detector mask: 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\nprm !packing_density_cap 0.5 min 0.1 max 1   ' fraction of the capillary volume filled by powder: ESTIMATE it (not refinable together with beq)\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv = Get(mixture_MAC) Get(mixture_density_g_on_cm3) packing_density_cap; : 0   ' mu (1/cm) = mass absorption coeff. x density x packing, from the phases; ': 0' is only the starting value\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n",
    "fe": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | capillary ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 5.70   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 5.07   ' detector mask FE (3 mm), from the file name; 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\nprm !packing_density_cap 0.5 min 0.1 max 1   ' fraction of the capillary volume filled by powder: ESTIMATE it (not refinable together with beq)\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv = Get(mixture_MAC) Get(mixture_density_g_on_cm3) packing_density_cap; : 0   ' mu (1/cm) = mass absorption coeff. x density x packing, from the phases; ': 0' is only the starting value\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n",
    "fl": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | capillary ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 5.70   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 7.86   ' detector mask FL (8 mm), from the file name; 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\nprm !packing_density_cap 0.5 min 0.1 max 1   ' fraction of the capillary volume filled by powder: ESTIMATE it (not refinable together with beq)\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv = Get(mixture_MAC) Get(mixture_density_g_on_cm3) packing_density_cap; : 0   ' mu (1/cm) = mass absorption coeff. x density x packing, from the phases; ': 0' is only the starting value\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n"
   },
   "pkfit": {
    "default": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | capillary ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 5.70   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 7.86   ' detector mask: 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv @ 30 min 0.1 max 500   ' no phases to compute it from: refine mu (1/cm)\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n",
    "fe": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | capillary ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 5.70   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 5.07   ' detector mask FE (3 mm), from the file name; 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv @ 30 min 0.1 max 500   ' no phases to compute it from: refine mu (1/cm)\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n",
    "fl": "\n'=== Stoe STADI-P | Cu Ka1, Ge(111) | Mythen 1K | capillary ===\n'Si NIST 640d calibration (29/10/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 27.28)\nCuKa1(0.0001)\nRadius(191)\nth2_offset = -0.000011 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.94\n\tsample_length 5.70   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 7.86   ' detector mask FL (8 mm), from the file name; 3 mm 5.07 | 8 mm 7.86\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv @ 30 min 0.1 max 500   ' no phases to compute it from: refine mu (1/cm)\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n"
   }
  }
 },
 "mo": {
  "trans": {
   "riet": {
    "default": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 1.57           ' holder mask: 3 mm 1.57 | 8 mm 4.79\n\treceiving_slit_length 8.07   ' detector mask: 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\nSS(!shift, 0.12)   ' film plane vs holder axis (LaB6 660c, 05/11/2026): keep fixed\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\nFilm_Absorption(mut, 0.5)        ' absorption ACTIVE: mu*t refined (keep beq fixed: they are correlated); off = Film_Absorption(!mut, 0)\n",
    "fe_fe": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 1.57           ' holder mask FE (3 mm), from the file name; 3 mm 1.57 | 8 mm 4.79\n\treceiving_slit_length 4.88   ' detector mask FE (3 mm), from the file name; 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\nSS(!shift, 0.12)   ' film plane vs holder axis (LaB6 660c, 05/11/2026): keep fixed\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\nFilm_Absorption(mut, 0.5)        ' absorption ACTIVE: mu*t refined (keep beq fixed: they are correlated); off = Film_Absorption(!mut, 0)\n",
    "fe_fl": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 1.57           ' holder mask FE (3 mm), from the file name; 3 mm 1.57 | 8 mm 4.79\n\treceiving_slit_length 8.07   ' detector mask FL (8 mm), from the file name; 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\nSS(!shift, 0.12)   ' film plane vs holder axis (LaB6 660c, 05/11/2026): keep fixed\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\nFilm_Absorption(mut, 0.5)        ' absorption ACTIVE: mu*t refined (keep beq fixed: they are correlated); off = Film_Absorption(!mut, 0)\n",
    "fl_fe": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 4.79           ' holder mask FL (8 mm), from the file name; 3 mm 1.57 | 8 mm 4.79\n\treceiving_slit_length 4.88   ' detector mask FE (3 mm), from the file name; 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\nSS(!shift, 0.134)   ' film plane vs holder axis (LaB6 660c, 05/11/2026): keep fixed\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\nFilm_Absorption(mut, 0.5)        ' absorption ACTIVE: mu*t refined (keep beq fixed: they are correlated); off = Film_Absorption(!mut, 0)\n",
    "fl_fl": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 4.79           ' holder mask FL (8 mm), from the file name; 3 mm 1.57 | 8 mm 4.79\n\treceiving_slit_length 8.07   ' detector mask FL (8 mm), from the file name; 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\nSS(!shift, 0.134)   ' film plane vs holder axis (LaB6 660c, 05/11/2026): keep fixed\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\nFilm_Absorption(mut, 0.5)        ' absorption ACTIVE: mu*t refined (keep beq fixed: they are correlated); off = Film_Absorption(!mut, 0)\n"
   },
   "pkfit": {
    "default": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 1.57           ' holder mask: 3 mm 1.57 | 8 mm 4.79\n\treceiving_slit_length 8.07   ' detector mask: 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\nSS(!shift, 0.12)   ' film plane vs holder axis (LaB6 660c, 05/11/2026): keep fixed\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\n",
    "fe_fe": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 1.57           ' holder mask FE (3 mm), from the file name; 3 mm 1.57 | 8 mm 4.79\n\treceiving_slit_length 4.88   ' detector mask FE (3 mm), from the file name; 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\nSS(!shift, 0.12)   ' film plane vs holder axis (LaB6 660c, 05/11/2026): keep fixed\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\n",
    "fe_fl": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 1.57           ' holder mask FE (3 mm), from the file name; 3 mm 1.57 | 8 mm 4.79\n\treceiving_slit_length 8.07   ' detector mask FL (8 mm), from the file name; 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\nSS(!shift, 0.12)   ' film plane vs holder axis (LaB6 660c, 05/11/2026): keep fixed\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\n",
    "fl_fe": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 4.79           ' holder mask FL (8 mm), from the file name; 3 mm 1.57 | 8 mm 4.79\n\treceiving_slit_length 4.88   ' detector mask FE (3 mm), from the file name; 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\nSS(!shift, 0.134)   ' film plane vs holder axis (LaB6 660c, 05/11/2026): keep fixed\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\n",
    "fl_fl": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | film, 2theta:omega ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 4.79           ' holder mask FL (8 mm), from the file name; 3 mm 1.57 | 8 mm 4.79\n\treceiving_slit_length 8.07   ' detector mask FL (8 mm), from the file name; 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\nSS(!shift, 0.134)   ' film plane vs holder axis (LaB6 660c, 05/11/2026): keep fixed\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\n"
   }
  },
  "cap": {
   "riet": {
    "default": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | capillary ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 8.69   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 8.07   ' detector mask: 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\nprm !packing_density_cap 0.5 min 0.1 max 1   ' fraction of the capillary volume filled by powder: ESTIMATE it (not refinable together with beq)\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv = Get(mixture_MAC) Get(mixture_density_g_on_cm3) packing_density_cap; : 0   ' mu (1/cm) = mass absorption coeff. x density x packing, from the phases; ': 0' is only the starting value\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n",
    "fe": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | capillary ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 8.69   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 4.88   ' detector mask FE (3 mm), from the file name; 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\nprm !packing_density_cap 0.5 min 0.1 max 1   ' fraction of the capillary volume filled by powder: ESTIMATE it (not refinable together with beq)\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv = Get(mixture_MAC) Get(mixture_density_g_on_cm3) packing_density_cap; : 0   ' mu (1/cm) = mass absorption coeff. x density x packing, from the phases; ': 0' is only the starting value\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n",
    "fl": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | capillary ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 8.69   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 8.07   ' detector mask FL (8 mm), from the file name; 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\nprm !packing_density_cap 0.5 min 0.1 max 1   ' fraction of the capillary volume filled by powder: ESTIMATE it (not refinable together with beq)\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv = Get(mixture_MAC) Get(mixture_density_g_on_cm3) packing_density_cap; : 0   ' mu (1/cm) = mass absorption coeff. x density x packing, from the phases; ': 0' is only the starting value\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n"
   },
   "pkfit": {
    "default": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | capillary ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 8.69   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 8.07   ' detector mask: 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv @ 30 min 0.1 max 500   ' no phases to compute it from: refine mu (1/cm)\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n",
    "fe": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | capillary ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 8.69   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 4.88   ' detector mask FE (3 mm), from the file name; 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv @ 30 min 0.1 max 500   ' no phases to compute it from: refine mu (1/cm)\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n",
    "fl": "\n'=== Stoe STADI-P | Mo Ka1, Ge(111) | Mythen 1K | capillary ===\n'LaB6 660c calibration (05/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 12.47)\nMoKa1(0.0001)\nRadius(191)\nth2_offset = 0.000033 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.00\n\tsample_length 8.69   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 8.07   ' detector mask FL (8 mm), from the file name; 3 mm 4.88 | 8 mm 8.07\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv @ 30 min 0.1 max 500   ' no phases to compute it from: refine mu (1/cm)\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n"
   }
  }
 },
 "ag": {
  "trans": {
   "riet": {
    "default": "\n'=== Stoe STADI-P | Ag Ka1, Ge(111) | Mythen2 4K, calibrated with 1 detector (1d), also used for 4d | film, 2theta:omega ===\n'LaB6 660c + Si NIST 640d calibration (04/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 9.82)\nAgKa1(0.0001)\nRadius(191)\nth2_offset = 0.000172 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.34\n\tsample_length 1.90           ' holder mask: 3 mm 1.90 | 8 mm 4.14\n\treceiving_slit_length 8.00   ' Mythen2: no detector mask\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\nFilm_Absorption(mut, 0.3)        ' absorption ACTIVE: mu*t refined (keep beq fixed: they are correlated); off = Film_Absorption(!mut, 0)\n",
    "fe": "\n'=== Stoe STADI-P | Ag Ka1, Ge(111) | Mythen2 4K, calibrated with 1 detector (1d), also used for 4d | film, 2theta:omega ===\n'LaB6 660c + Si NIST 640d calibration (04/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 9.82)\nAgKa1(0.0001)\nRadius(191)\nth2_offset = 0.000172 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.34\n\tsample_length 1.90           ' holder mask FE (3 mm), from the file name; 3 mm 1.90 | 8 mm 4.14\n\treceiving_slit_length 8.00   ' Mythen2: no detector mask\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\nFilm_Absorption(mut, 0.3)        ' absorption ACTIVE: mu*t refined (keep beq fixed: they are correlated); off = Film_Absorption(!mut, 0)\n",
    "fl": "\n'=== Stoe STADI-P | Ag Ka1, Ge(111) | Mythen2 4K, calibrated with 1 detector (1d), also used for 4d | film, 2theta:omega ===\n'LaB6 660c + Si NIST 640d calibration (04/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 9.82)\nAgKa1(0.0001)\nRadius(191)\nth2_offset = 0.000172 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.34\n\tsample_length 4.14           ' holder mask FL (8 mm), from the file name; 3 mm 1.90 | 8 mm 4.14\n\treceiving_slit_length 8.00   ' Mythen2: no detector mask\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\nFilm_Absorption(mut, 0.3)        ' absorption ACTIVE: mu*t refined (keep beq fixed: they are correlated); off = Film_Absorption(!mut, 0)\n"
   },
   "pkfit": {
    "default": "\n'=== Stoe STADI-P | Ag Ka1, Ge(111) | Mythen2 4K, calibrated with 1 detector (1d), also used for 4d | film, 2theta:omega ===\n'LaB6 660c + Si NIST 640d calibration (04/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 9.82)\nAgKa1(0.0001)\nRadius(191)\nth2_offset = 0.000172 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.34\n\tsample_length 1.90           ' holder mask: 3 mm 1.90 | 8 mm 4.14\n\treceiving_slit_length 8.00   ' Mythen2: no detector mask\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\n",
    "fe": "\n'=== Stoe STADI-P | Ag Ka1, Ge(111) | Mythen2 4K, calibrated with 1 detector (1d), also used for 4d | film, 2theta:omega ===\n'LaB6 660c + Si NIST 640d calibration (04/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 9.82)\nAgKa1(0.0001)\nRadius(191)\nth2_offset = 0.000172 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.34\n\tsample_length 1.90           ' holder mask FE (3 mm), from the file name; 3 mm 1.90 | 8 mm 4.14\n\treceiving_slit_length 8.00   ' Mythen2: no detector mask\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\n",
    "fl": "\n'=== Stoe STADI-P | Ag Ka1, Ge(111) | Mythen2 4K, calibrated with 1 detector (1d), also used for 4d | film, 2theta:omega ===\n'LaB6 660c + Si NIST 640d calibration (04/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 9.82)\nAgKa1(0.0001)\nRadius(191)\nth2_offset = 0.000172 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.34\n\tsample_length 4.14           ' holder mask FL (8 mm), from the file name; 3 mm 1.90 | 8 mm 4.14\n\treceiving_slit_length 8.00   ' Mythen2: no detector mask\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS(shift, 0)                 ' film off-centre (mm)\nFilm_Thickness(t_film, 0.25)    ' powder layer (mm)\n"
   }
  },
  "cap": {
   "riet": {
    "default": "\n'=== Stoe STADI-P | Ag Ka1, Ge(111) | Mythen2 4K, calibrated with 1 detector (1d), also used for 4d | capillary ===\n'LaB6 660c + Si NIST 640d calibration (04/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 9.82)\nAgKa1(0.0001)\nRadius(191)\nth2_offset = 0.000172 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.34\n\tsample_length 7.67   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 8.00   ' Mythen2: no detector mask\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\nprm !packing_density_cap 0.5 min 0.1 max 1   ' fraction of the capillary volume filled by powder: ESTIMATE it (not refinable together with beq)\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv = Get(mixture_MAC) Get(mixture_density_g_on_cm3) packing_density_cap; : 0   ' mu (1/cm) = mass absorption coeff. x density x packing, from the phases; ': 0' is only the starting value\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n",
    "any": "\n'=== Stoe STADI-P | Ag Ka1, Ge(111) | Mythen2 4K, calibrated with 1 detector (1d), also used for 4d | capillary ===\n'LaB6 660c + Si NIST 640d calibration (04/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 9.82)\nAgKa1(0.0001)\nRadius(191)\nth2_offset = 0.000172 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.34\n\tsample_length 7.67   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 8.00   ' Mythen2: no detector mask\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\nprm !packing_density_cap 0.5 min 0.1 max 1   ' fraction of the capillary volume filled by powder: ESTIMATE it (not refinable together with beq)\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv = Get(mixture_MAC) Get(mixture_density_g_on_cm3) packing_density_cap; : 0   ' mu (1/cm) = mass absorption coeff. x density x packing, from the phases; ': 0' is only the starting value\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n"
   },
   "pkfit": {
    "default": "\n'=== Stoe STADI-P | Ag Ka1, Ge(111) | Mythen2 4K, calibrated with 1 detector (1d), also used for 4d | capillary ===\n'LaB6 660c + Si NIST 640d calibration (04/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 9.82)\nAgKa1(0.0001)\nRadius(191)\nth2_offset = 0.000172 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.34\n\tsample_length 7.67   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 8.00   ' Mythen2: no detector mask\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv @ 30 min 0.1 max 500   ' no phases to compute it from: refine mu (1/cm)\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n",
    "any": "\n'=== Stoe STADI-P | Ag Ka1, Ge(111) | Mythen2 4K, calibrated with 1 detector (1d), also used for 4d | capillary ===\n'LaB6 660c + Si NIST 640d calibration (04/11/2026): keep the instrument values fixed\nLP_Factor(!th2_monochromator, 9.82)\nAgKa1(0.0001)\nRadius(191)\nth2_offset = 0.000172 2 Th Rad;   ' 2theta scale\naxial_conv\n\tfilament_length 6.34\n\tsample_length 7.67   ' beam height on the capillary (mm), calibrated\n\treceiving_slit_length 8.00   ' Mythen2: no detector mask\n\taxial_n_beta 30\nSlit_Width(0.05)\nZE(zero, 0)\n'SS_Capillary(shift, 0)         ' capillary off-centre along the beam (mm): free it only if the peaks are displaced\ncapillary_diameter_mm !capdia_mm 0.5   ' inner diameter (mm); taken from capillXXmm in the file name\n\tcapillary_u_cm_inv @ 30 min 0.1 max 500   ' no phases to compute it from: refine mu (1/cm)\n\tcapillary_convergent_beam   ' beam converging on the detector circle (Coelho & Rowles 2017)\n\tcapillary_focal_length_mm 191   ' = goniometer radius: the Ge(111) monochromator focuses on the detector circle\n\tcapillary_xy_n 40   ' grid points across the capillary (numerical integration)\n"
   }
  }
 }
}""")

MACROS = r"""' Stoe STADI-P macros of the LCCEM (UFABC), written into this file so it runs without lccem_stadip.inc.
' LCCEM_SS             flat film, symmetric 2theta:omega transmission: delta 2theta = 2 d sin(theta) / R
'                      (Rowles & Buckley 2017, eq. 40)
' LCCEM_SS_Capillary   capillary off-centre along the primary beam: delta 2theta = d sin(2 theta) / R
' LCCEM_Film_Thickness powder layer of thickness t (mm) centred on the goniometer axis: box of width
'                      2 t sin(theta) / R (Rowles & Buckley 2017, eq. 37)
' LCCEM_Film_Absorption irradiated volume and absorption exp(-mu t / cos(theta)) / cos(theta); mu t and
'                      beq are strongly correlated, so refine mu t only with beq fixed
macro LCCEM_SS(v)  { LCCEM_SS(, v) }
macro LCCEM_SS(d, v)
   {
      #m_argu d
      If_Prm_Eqn_Rpt(d, v, min = Val-2; max = Val+2; del 0.001)
      th2_offset = 2 Rad CeV(d,v) Sin(Th) / Rs;
   }
macro LCCEM_SS_Capillary(v)  { LCCEM_SS_Capillary(, v) }
macro LCCEM_SS_Capillary(d, v)
   {
      #m_argu d
      If_Prm_Eqn_Rpt(d, v, min = Val-2; max = Val+2; del 0.001)
      th2_offset = Rad ArcSin(CeV(d,v) Sin(2 Th) / Rs);
   }
macro LCCEM_Film_Thickness(t, tv)
   {
      #m_argu t
      If_Prm_Eqn_Rpt(t, tv, min 0.005 max 1)
      hat = 2 Rad CeV(t, tv) Sin(Th) / Rs; num_hats 1
   }
macro LCCEM_Film_Absorption(m, mv)
   {
      #m_argu m
      If_Prm_Eqn_Rpt(m, mv, min 0 max 20)
      scale_pks = Exp(-CeV(m, mv) / Cos(Th)) / Cos(Th);
   }
"""

TEMPLATE = r"""'--- Instrument description: uncomment each line and replace the <...> with your values ---
'Goniometer radius (mm), found in the instrument manual:
'Radius(<radius_mm>)
'Monochromator. Incident-beam crystal: 2theta of its reflection (deg), e.g. Ge(111) with Cu Ka1 is 27.3;
'no monochromator: LP_Factor(0); diffracted-beam graphite: LP_Factor(!th2_monochromator, 26.4):
'LP_Factor(!th2_monochromator, <2theta_mono_deg>)
'Axial divergence (mm): X-ray source length, irradiated sample length, detector or receiving slit length.
'Delete the block when the instrument has Soller slits and use Full_Axial_Model instead:
'axial_conv
'    filament_length <source_mm>
'    sample_length <sample_mm>
'    receiving_slit_length <receiving_mm>
'    axial_n_beta 30
'Equatorial slit or pixel width (deg or mm as the instrument defines it; 0.05 is a typical strip pitch):
'Slit_Width(<slit>)
'Zero error and sample displacement/transparency (refine on a standard, then fix):
'ZE(zero, 0)
'th2_offset = 0 2 Th Rad;
'Geometry-specific lines, only the ones that apply: see the commented absorption options below.
"""

_NAMES = ("SS_Capillary", "SS", "Film_Thickness", "Film_Absorption")
_MASK = ("fe", "fl")
_DET = ("fe", "fl", "1d", "4d")
RADIATIONS = ("cu", "mo", "ag")


def uses_embedded_macros(text):
    """The block text with its macro calls renamed to the LCCEM_ ones that MACROS defines."""
    for n in _NAMES:
        text = re.sub(r"(?<![A-Za-z0-9_])" + n + r"(?=\()", "LCCEM_" + n, text)
    return text


def parse_name(name):
    """Mask pattern of a data file name: dict(kind 'film'/'cap'/None, hold, det, nd, diameter)."""
    base = re.sub(r"\.[a-z0-9]{1,4}$", "", str(name or "").replace("\\", "/").split("/")[-1].lower())
    tok = [t for t in re.split(r"[_\-\s.]+", base) if t]
    out = {"kind": None, "hold": None, "det": None, "nd": None, "diameter": None}
    cap = next((i for i, t in enumerate(tok) if t.startswith("capill")), -1)
    if cap >= 0:
        out["kind"] = "cap"
        m = re.search(r"capill[a-z]*[_\-\s]?(\d+(?:\.\d+)?)\s*mm", base)
        if m:
            d = m.group(1)
            out["diameter"] = (float(d) if "." in d else int(d) / 10 if len(d) == 2 else int(d))
        for i in range(len(tok) - 1, cap, -1):
            if tok[i] in _DET:
                if tok[i] in ("1d", "4d"):
                    out["nd"] = tok[i]
                elif not out["det"]:
                    out["det"] = tok[i]
                if out["det"] and out["nd"]:
                    break
        return out
    for i in range(len(tok) - 2, -1, -1):
        if tok[i] in _MASK and tok[i + 1] in _DET:
            out["kind"], out["hold"] = "film", tok[i]
            if tok[i + 1] in ("1d", "4d"):
                out["nd"] = tok[i + 1]
            else:
                out["det"] = tok[i + 1]
            return out
    return out


def pick_block(rad, geo, parsed, mode="riet"):
    """(text, note, warn) for radiation 'cu'/'mo'/'ag', geometry 'trans'/'cap'; None if there is no such block."""
    sets = BLOCKS.get(rad, {}).get(geo, {}).get(mode)
    if not sets:
        return None
    key, note = None, ""
    if geo == "trans":
        if parsed["kind"] == "film" and parsed["hold"]:
            if rad == "ag":
                key = parsed["hold"]
                note = f"holder mask {parsed['hold'].upper()} ({3 if parsed['hold'] == 'fe' else 8} mm); Ag has no detector mask"
            elif parsed["det"]:
                key = f"{parsed['hold']}_{parsed['det']}"
                note = (f"holder {parsed['hold'].upper()} ({3 if parsed['hold'] == 'fe' else 8} mm) + "
                        f"detector {parsed['det'].upper()} ({3 if parsed['det'] == 'fe' else 8} mm)")
    elif rad == "ag":
        key, note = "any", "Ag capillary"
    elif parsed["kind"] == "cap" and parsed["det"]:
        key = parsed["det"]
        note = f"detector {parsed['det'].upper()} ({3 if parsed['det'] == 'fe' else 8} mm)"
    warn = False
    if key and key in sets:
        text = sets[key]
    else:
        text, warn = sets["default"], True
        note = ("no holder_detector masks (fe/fl) in the data file name: routine FE holder + FL detector used"
                if geo == "trans" else
                "no detector mask (fe/fl) in the data file name: routine FL detector used")
        if parsed["kind"] and ((geo == "trans") != (parsed["kind"] == "film")):
            note += f" (the name looks like a {'capillary' if parsed['kind'] == 'cap' else 'film'} measurement)"
    if geo == "cap" and parsed["diameter"]:
        text = re.sub(r"(capillary_diameter_mm\s+!?capdia_mm\s+)[\d.]+", lambda m: f"{m.group(1)}{parsed['diameter']}", text)
        note += f"; capillary diameter {parsed['diameter']} mm"
    return text, note, warn
