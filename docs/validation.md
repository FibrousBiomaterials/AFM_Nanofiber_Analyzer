# Evaluation on particular data

[Analysis algorithms](algorithms.md) explains what each stage of the analysis
computes. This page collects what the stages did on particular data: the scans
bundled with the repository, and synthetic scans drawn with a known answer.
Several defaults of the code were chosen by looking at these results, and the
page says which.

**Every number on this page describes the data it was measured on, not the
algorithm.** The bundled scans are 3<!--m:kink_reference.scans--> images of two specimens: the higher-plant TOC and
Bruker NDTOC scans image the same dispersion, the latter recorded to test reading
Bruker data. The synthetic scans are drawn with fixed fiber and probe
shapes. Neither tells how the analysis behaves on another specimen, another
instrument or another scan size. A result here shows the kind of behaviour worth
checking for; whether it holds on your images is decided by looking at your
images.

## Data and how the numbers are kept

| Data | What it is | Code |
|---|---|---|
| Bundled scans | a tunicate CNF scan (`testdata/TunicateACTOCCNF.txt`), a higher-plant TOC scan (`testdata/_20250318-164122_T.ssp .txt`), and a Bruker NDTOC scan (`testdata/NDTOC250306.000.txt`); the two samples `testdata/sample_anisotropic.txt` and `testdata/sample_isotropic.txt` are crops of the tunicate scan and are not used | `SCANS` in `scripts/kink_reference_score.py` |
| Visual reference | kinks marked on the height images of the bundled scans by an AI coding agent (Claude Code), which viewed each fiber on an enlarged crop of the height image with no detector output drawn on it, although for some fibers it already knew where the detector then in use placed kinks: 53<!--m:kink_reference.clear_marks--> clear kinks | `docs/data/ai_kink_marks.csv`, read by `load_reference` in `scripts/kink_reference_score.py` |
| Human marks | kinks two people marked on the bundled scans, with no detector kinks drawn (§4.19): 80<!--m:kink_reference_human.all.A.ref--> and 122<!--m:kink_reference_human.all.B.ref--> clear marks | `docs/data/human_kink_marks.csv`, read by `load_human_reference` in `scripts/kink_reference_score.py` |
| Synthetic suite | scans drawn with a known centerline and known corners: 2<!--c:scripts/synthetic_suite.py::NMPX--> nm pixels, apparent width $W$ = 8<!--c:scripts/synthetic_suite.py::W--> px | `scripts/synthetic_suite.py` |
| Kink-rule sweep | synthetic kinked, straight, arc and sine fibers over apparent width and pixel noise | `scripts/kink_rule_sweep.py` |
| Ground-truth benchmark | synthetic scans at the conditions of the bundled scans, with fibers of known height, length, apparent width and kinks on a background, particles and glitch bands taken from each scan (§7) | `scripts/ground_truth_benchmark.py` |

Every number is produced by an experiment of `scripts/measure_docs.py`, named
in the text, and carries a hidden marker that `scripts/check_doc_numbers.py`
compares with the recording in `tests/doc_measurements.json`. When the code an
experiment ran on has changed what it computes and the regression goldens of
the bundled scans (`tests/strict_regression_golden.json`,
`tests/measurement_regression_golden.json`) have moved since the experiment
ran, the check fails until the experiment is run again. The goldens hold the
bundled scans only, so a change that moves a result on synthetic scans or at
other settings alone is not caught by this check (AGENTS.md §8.15).

## 1. Background calibration

See [Analysis algorithms](algorithms.md) §1.

### 1.1 Tilt and bowl of the bundled scans

| Scan | Plane slope (nm/px) | Fall across a masked fiber (nm) | Bowl, peak to peak (nm) | Median height under the skeleton (nm) |
|---|---|---|---|---|
| tunicate CNF | 0.23<!--m:bg_stats.tunicate.plane_slope_nm_per_px--> | 3.8<!--m:bg_stats.tunicate.drop_across_hole_nm--> | 15.2<!--m:bg_stats.tunicate.quadratic_p2p_nm--> | 7.9<!--m:bg_stats.tunicate.skeleton_height_median_nm--> |
| higher-plant TOC | 0.001<!--m:bg_stats.hplantTOC.plane_slope_nm_per_px--> | 0.01<!--m:bg_stats.hplantTOC.drop_across_hole_nm--> | 1.7<!--m:bg_stats.hplantTOC.quadratic_p2p_nm--> | 1.7<!--m:bg_stats.hplantTOC.skeleton_height_median_nm--> |
| Bruker NDTOC | 0.003<!--m:bg_stats.NDTOC.plane_slope_nm_per_px--> | 0.04<!--m:bg_stats.NDTOC.drop_across_hole_nm--> | 21.9<!--m:bg_stats.NDTOC.quadratic_p2p_nm--> | 2.1<!--m:bg_stats.NDTOC.skeleton_height_median_nm--> |

The plane slope is that of the least-squares plane through the raw heights;
the fall is that slope times the median width of the dilated fiber mask; the
bowl is the peak-to-peak of the quadratic terms of a second-order surface
fitted after the plane; the height is the median calibrated height under the
default skeleton (experiment bg_stats). On the tunicate scan the background
falls 3.8<!--m:bg_stats.tunicate.drop_across_hole_nm--> nm across one masked fiber whose median height is 7.9<!--m:bg_stats.tunicate.skeleton_height_median_nm--> nm. The
higher-plant and Bruker scans are level as planes, but the Bruker scan's bowl
alone spans 21.9<!--m:bg_stats.NDTOC.quadratic_p2p_nm--> nm. The trend surface of the background calibration is
second-order rather than a plane because of scans like the last.

### 1.2 Fill accuracy with and without detrending

On 13<!--m:bg_fill.holes--> square holes of 21<!--m:bg_fill.hole_size_px--> px cut into fiber-free background of the tunicate
scan (experiment bg_fill), the filled values departed from the heights actually
measured there by 2.4<!--m:bg_fill.none.nearest.fill_error_median_nm--> nm with nearest-neighbour propagation and 1.7<!--m:bg_fill.none.inpaint.fill_error_median_nm--> nm with
inpainting when nothing was detrended, and by 0.31<!--m:bg_fill.quadratic.nearest.fill_error_median_nm--> nm and 0.25<!--m:bg_fill.quadratic.inpaint.fill_error_median_nm--> nm after the
quadratic trend was removed (the median over the holes of the largest
departure in each). On these holes the detrending, not the filler, set the
accuracy, and a plane did almost as well as the quadratic surface (0.31<!--m:bg_fill.plane.nearest.fill_error_median_nm--> nm
against 0.31<!--m:bg_fill.quadratic.nearest.fill_error_median_nm--> nm with nearest-neighbour fill).

### 1.3 The fill used up to 1.0.0

Without detrending, the inpainting used up to 1.0.0 departed from the true
background by 1.7<!--m:bg_fill.none.inpaint.fill_error_median_nm--> nm on the tunicate holes above. Running the calibrator of release
1.0.0 (from tag `v1.0.0`) on a synthetic scan with one 8<!--m:bg_legacy_halo.fiber_height_nm--> nm fiber across a
0.24<!--m:bg_legacy_halo.slope_nm_per_px--> nm/px plane (experiment bg_legacy_halo), the calibrated background beside
the fiber ranged from −0.76<!--m:bg_legacy_halo.v1_0_0.beside_min_nm--> to +0.77<!--m:bg_legacy_halo.v1_0_0.beside_max_nm--> nm, beyond the default binarization
threshold of 0.3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.global_threshold--> nm; the current code leaves −0.21<!--m:bg_legacy_halo.current.beside_min_nm--> to +0.18<!--m:bg_legacy_halo.current.beside_max_nm--> nm there.

### 1.4 `tophat` at the border

On a ramp of 0.24<!--m:tophat_border.slope_nm_per_px--> nm/px, a little steeper than the steepest plane of the bundled
scans (0.23<!--m:bg_stats.tunicate.plane_slope_nm_per_px--> nm/px, §1.1),
opening the raw heights with the 25<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.tophat_se_size-->-px element leaves a band
**3.1<!--m:tophat_border.raw.uphill_band_max_nm--> nm** high within 12<!--n:definition--> px of the uphill edge, far above the
0.3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.global_threshold--> nm binarization threshold; opening the detrended heights leaves
0.29<!--m:tophat_border.detrended.uphill_band_max_nm--> nm (experiment tophat_border).

### 1.5 The axis of `spline1d`

Each test input was calibrated by `trendfill` and by `spline1d` along `'x'` and
along `'y'`, everything else at the defaults (experiment spline1d_axis). On the
background (pixels more than 5<!--n:definition--> px from the union of the three binarized
masks), the table gives the spread (standard deviation, nm) of the per-row
medians, which grows with horizontal stripes, and of the per-column medians,
which grows with vertical ones.

| Input | Rows, `trendfill` | Rows, `'x'` | Rows, `'y'` | Columns, `trendfill` | Columns, `'x'` | Columns, `'y'` |
|---|---|---|---|---|---|---|
| tunicate CNF | 0.010<!--m:spline1d_axis.tunicate.trendfill.row_median_std_nm--> | 0.007<!--m:spline1d_axis.tunicate.x.row_median_std_nm--> | 0.075<!--m:spline1d_axis.tunicate.y.row_median_std_nm--> | 0.011<!--m:spline1d_axis.tunicate.trendfill.column_median_std_nm--> | 0.017<!--m:spline1d_axis.tunicate.x.column_median_std_nm--> | 0.015<!--m:spline1d_axis.tunicate.y.column_median_std_nm--> |
| higher-plant TOC | 0.292<!--m:spline1d_axis.hplantTOC.trendfill.row_median_std_nm--> | 0.006<!--m:spline1d_axis.hplantTOC.x.row_median_std_nm--> | 0.313<!--m:spline1d_axis.hplantTOC.y.row_median_std_nm--> | 0.005<!--m:spline1d_axis.hplantTOC.trendfill.column_median_std_nm--> | 0.006<!--m:spline1d_axis.hplantTOC.x.column_median_std_nm--> | 0.009<!--m:spline1d_axis.hplantTOC.y.column_median_std_nm--> |
| Bruker NDTOC | 0.019<!--m:spline1d_axis.NDTOC.trendfill.row_median_std_nm--> | 0.019<!--m:spline1d_axis.NDTOC.x.row_median_std_nm--> | 0.306<!--m:spline1d_axis.NDTOC.y.row_median_std_nm--> | 0.015<!--m:spline1d_axis.NDTOC.trendfill.column_median_std_nm--> | 0.015<!--m:spline1d_axis.NDTOC.x.column_median_std_nm--> | 0.036<!--m:spline1d_axis.NDTOC.y.column_median_std_nm--> |

Along `'y'`, the per-row spread was larger than with `trendfill` on every
input. Rendered, the calibrated images along `'y'` carry bright and dark
horizontal bands across the whole image on the tunicate, Bruker and higher-plant
inputs, and the scan-line glitch of the higher-plant scan stays. Along `'x'`,
that glitch is removed on the higher-plant scan, and a horizontal streak
that `trendfill` leaves on the tunicate scan is gone; but a dark rim, visibly
deeper than with `trendfill`, forms along the right side of fibers running
close to vertical on the tunicate scan. On that input the per-column spread
along `'x'` is clearly larger than with `trendfill`; on the higher-plant and
Bruker scans it is nearly the same.

To check vertical stripes, each test input was rotated by 90<!--n:definition-->° (`np.rot90`), so
that its scan lines become columns and its line offsets vertical stripes, and
the same comparison was repeated (experiment spline1d_axis_rotated). The table
gives the per-column spread on the rotated inputs.

| Input (rotated) | Columns, `trendfill` | Columns, `'x'` | Columns, `'y'` |
|---|---|---|---|
| tunicate CNF | 0.069<!--m:spline1d_axis_rotated.tunicate.trendfill.column_median_std_nm--> | 0.125<!--m:spline1d_axis_rotated.tunicate.x.column_median_std_nm--> | 0.072<!--m:spline1d_axis_rotated.tunicate.y.column_median_std_nm--> |
| higher-plant TOC | 0.040<!--m:spline1d_axis_rotated.hplantTOC.trendfill.column_median_std_nm--> | 0.074<!--m:spline1d_axis_rotated.hplantTOC.x.column_median_std_nm--> | 0.040<!--m:spline1d_axis_rotated.hplantTOC.y.column_median_std_nm--> |
| Bruker NDTOC | 0.046<!--m:spline1d_axis_rotated.NDTOC.trendfill.column_median_std_nm--> | 0.261<!--m:spline1d_axis_rotated.NDTOC.x.column_median_std_nm--> | 0.047<!--m:spline1d_axis_rotated.NDTOC.y.column_median_std_nm--> |

On the two inputs other than the higher-plant scan, rotating made the spread
larger for every method, `trendfill` included (compare the first table), so
these numbers do not isolate what `'y'` does. Rendered, the scan-line glitch of
the higher-plant scan stays along `'y'` on the rotated image, as a bright
vertical band, whereas `'x'` removes it from the unrotated image. That band is
binarized as fiber on the rotated image, so it lies outside the background the
spread is taken over and is not in the table. On the rotated tunicate scan,
`trendfill` and `'y'` both leave fine vertical stripes across the whole image.
On these rotated test inputs, `'y'` did not remove the glitch that `'x'`
removes from the unrotated scan.

### 1.6 Smoothing along X only

Each test input was calibrated by the default `trendfill` with the
Savitzky–Golay smoothing of the background along X only, as the code does, and
along X and then Y (experiment savgol_axis). The table gives the spread
(standard deviation, nm) of the per-row medians of the background (pixels more
than 5<!--n:definition--> px from the union of the two binarized masks), which grows with
horizontal stripes.

| Input | Rows, X only | Rows, X and Y |
|---|---|---|
| tunicate CNF | 0.010<!--m:savgol_axis.tunicate.x_only.row_median_std_nm--> | 0.069<!--m:savgol_axis.tunicate.x_and_y.row_median_std_nm--> |
| higher-plant TOC | 0.292<!--m:savgol_axis.hplantTOC.x_only.row_median_std_nm--> | 0.297<!--m:savgol_axis.hplantTOC.x_and_y.row_median_std_nm--> |
| Bruker NDTOC | 0.015<!--m:savgol_axis.NDTOC.x_only.row_median_std_nm--> | 0.046<!--m:savgol_axis.NDTOC.x_and_y.row_median_std_nm--> |
Smoothing along Y as well made the per-row spread larger on every input.
Rendered, the images smoothed along both axes carry horizontal streaks across
the tunicate and higher-plant scans, which the X-only
smoothing does not leave; the Bruker scan looks much the same either way.

### 1.7 When `spline1d` adds the trend back

`spline1d`, like `trendfill`, adds the trend back after the Savitzky–Golay
smoothing. Each test input was calibrated by `spline1d` in this order and by
`spline1d` changed to add the trend back before the smoothing (experiment
spline1d_trend_order); the table gives the largest difference in calibrated
height (nm).

| Input | Largest difference (nm) |
|---|---|
| tunicate CNF | 0.006<!--m:spline1d_trend_order.tunicate.max_difference_nm--> |
| higher-plant TOC | 0.000<!--m:spline1d_trend_order.hplantTOC.max_difference_nm--> |
| Bruker NDTOC | 0.000<!--m:spline1d_trend_order.NDTOC.max_difference_nm--> |
Because the smoothing is linear, the two orders differ only by the trend minus
its smoothed self. On every input this difference is the same everywhere more
than half of `savgol_window` (15<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_window|v // 2--> pixels) from either end of a row, and is
largest at the row ends. It stays far below the 0.3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.global_threshold--> nm binarization threshold.

### 1.8 Scans whose fibers span many pixels

Every length the background methods use is a number of pixels
([Analysis algorithms](algorithms.md) §1), so a fiber spread over many pixels
can be subtracted in part as background. The bundled scans cannot show this,
because their fibers span few pixels, so scans of the same fibers at finer
pixels were built from them (experiment zoomed_background). From each bundled
scan, the default calibrated image smoothed by a Gaussian of 1<!--n:value tried--> px is taken
as the reference height and the background the default analysis subtracted is
the background. The reference is the default analysis at the scan's own pixel
size, so "kept" below measures what finer pixels lose relative to it, not the
error of the default analysis itself; this experiment does not measure the
absolute accuracy of the height, which §1.9 measures on synthetic fibers. The two tiles of 256<!--c:scripts/measure_docs.py::ZOOM_TILE--> px holding the most skeleton pixels are upsampled by each zoom factor, so the field
stays the same and the pixels become finer; white noise at the scan's own level
(0.027<!--m:zoomed_background.tunicate.noise_nm-->–0.064<!--m:zoomed_background.NDTOC.noise_nm--> nm) is added, and each method runs at its defaults through all four
stages. The fibers' apparent widths at the scans' own pixel size are
7.6<!--m:zoomed_background.hplantTOC.width_px-->–8.6<!--m:zoomed_background.NDTOC.width_px--> px, so a zoom factor $k$ spreads them over about $k$ times as many
pixels. "Kept" is the median of calibrated over reference height at the default
skeleton's points, ranged here over the tiles.

| Zoom | trendfill | spline1d | tophat |
|---|---|---|---|
| 1<!--n:value tried--> | 0.97–1.00<!--m:zoomed_background.trendfill.x1.kept_range--> | 0.99–1.01<!--m:zoomed_background.spline1d.x1.kept_range--> | 0.91–0.98<!--m:zoomed_background.tophat.x1.kept_range--> |
| 1.5<!--n:value tried--> | 0.61–1.00<!--m:zoomed_background.trendfill.x1.5.kept_range--> | 0.89–1.00<!--m:zoomed_background.spline1d.x1.5.kept_range--> | 0.79–0.95<!--m:zoomed_background.tophat.x1.5.kept_range--> |
| 2<!--n:value tried--> | 0.32–1.00<!--m:zoomed_background.trendfill.x2.kept_range--> | 0.63–1.00<!--m:zoomed_background.spline1d.x2.kept_range--> | 0.61–0.84<!--m:zoomed_background.tophat.x2.kept_range--> |
| 3<!--n:value tried--> | 0.13–0.96<!--m:zoomed_background.trendfill.x3.kept_range--> | 0.27–0.99<!--m:zoomed_background.spline1d.x3.kept_range--> | 0.29–0.46<!--m:zoomed_background.tophat.x3.kept_range--> |
| 4<!--n:value tried--> | 0.08–0.18<!--m:zoomed_background.trendfill.x4.kept_range--> | 0.13–0.93<!--m:zoomed_background.spline1d.x4.kept_range--> | 0.15–0.25<!--m:zoomed_background.tophat.x4.kept_range--> |

`background_warnings` (`afm_nanofiber_analyzer/pipeline.py`) was checked on every run; a run it
warned on with a suggested setting was analyzed again with that setting.

| Zoom | Runs | Kept below 0.9<!--n:definition--> | of which not warned | Warned | Warned with 0.97<!--n:definition--> or more kept |
|---|---|---|---|---|---|
| 1<!--n:value tried--> | 18<!--m:zoomed_background.x1.runs--> | 0<!--m:zoomed_background.x1.below_90--> | 0<!--m:zoomed_background.x1.below_90_unwarned--> | 3<!--m:zoomed_background.x1.warned--> | 2<!--m:zoomed_background.x1.warned_above_97--> |
| 1.5<!--n:value tried--> | 18<!--m:zoomed_background.x1.5.runs--> | 7<!--m:zoomed_background.x1.5.below_90--> | 1<!--m:zoomed_background.x1.5.below_90_unwarned--> | 10<!--m:zoomed_background.x1.5.warned--> | 1<!--m:zoomed_background.x1.5.warned_above_97--> |
| 2<!--n:value tried--> | 18<!--m:zoomed_background.x2.runs--> | 12<!--m:zoomed_background.x2.below_90--> | 0<!--m:zoomed_background.x2.below_90_unwarned--> | 13<!--m:zoomed_background.x2.warned--> | 0<!--m:zoomed_background.x2.warned_above_97--> |
| 3<!--n:value tried--> | 18<!--m:zoomed_background.x3.runs--> | 15<!--m:zoomed_background.x3.below_90--> | 3<!--m:zoomed_background.x3.below_90_unwarned--> | 14<!--m:zoomed_background.x3.warned--> | 1<!--m:zoomed_background.x3.warned_above_97--> |
| 4<!--n:value tried--> | 18<!--m:zoomed_background.x4.runs--> | 17<!--m:zoomed_background.x4.below_90--> | 3<!--m:zoomed_background.x4.below_90_unwarned--> | 15<!--m:zoomed_background.x4.warned--> | 0<!--m:zoomed_background.x4.warned_above_97--> |

A warning that no fiber width could be measured carries no setting to follow;
25<!--m:zoomed_background.warned_without_advice--> of the 55<!--m:zoomed_background.warned--> warned runs had only that. Analyzed again as suggested, the other warned
runs kept 0.51–1.01<!--m:zoomed_background.followed.kept_range--> of their height, with the background error's 95<!--n:definition-->th percentile at most
0.24<!--m:zoomed_background.followed.bg95_max--> nm, and 7<!--m:zoomed_background.followed.still_warned--> of them were warned on again; the lowest, 0.51<!--m:zoomed_background.x4.followed_kept_range[0]-->, is a run at a zoom
of 4<!--n:value tried-->. Of the runs that kept less than 0.9<!--n:definition--> of their height, the
warning missed 1<!--m:zoomed_background.x1.5.below_90_unwarned--> at a zoom of 1.5<!--n:value tried-->, 3<!--m:zoomed_background.x3.below_90_unwarned--> at 3<!--n:value tried--> and 3<!--m:zoomed_background.x4.below_90_unwarned--> at 4<!--n:value tried-->. §1.10 separates the warnings that
predict from the apparent width from those that measure the calibrated image.

### 1.9 Synthetic fibers of known height

No bundled scan has a known fiber height, so straight fibers of known height
were drawn and analyzed (experiment synthetic_height): three parallel cylinders
of diameter $D$ = 2<!--n:value tried-->, 4<!--n:value tried--> or 8<!--n:value tried--> nm under a spherical probe apex of radius 15<!--c:scripts/synthetic_suite.py::TIP--> nm, in scans
of 320<!--n:value tried--> × 320<!--n:value tried--> px at 1<!--n:value tried-->, 2<!--n:value tried-->, 5<!--n:value tried--> and 10<!--n:value tried--> nm pixels, with the tilt, roughness and line noise of
the synthetic suite and pixel noise of 0.05<!--n:value tried--> or 0.2<!--n:value tried--> nm. The probe's cross-section of
each cylinder is evaluated at every pixel centre, as a scan samples the
surface. Three quantities are read on the middle 80<!--n:definition--> % of each fiber and divided
by $D$: the height the pixel grid can show (the fiber-only image at the pixels
nearest the axis), the height background calibration removed at those pixels
(the median of the fiber-only image minus the calibrated image), and the
reported height (the median of the traced fibers' height samples). With
`trendfill` and 0.05<!--n:value tried--> nm noise:

| Pixel size | $D$ | $W$ | Pixel grid shows | Removed | Reported |
|---|---|---|---|---|---|
| 1<!--n:value tried--> nm | 2<!--n:value tried--> nm | 11.1<!--m:synthetic_height.px1.d2.w_px--> px | 1.00<!--m:synthetic_height.px1.d2.n0.05.peak--> | 0.13<!--m:synthetic_height.trendfill.px1.d2.n0.05.bg_loss--> | 0.94<!--m:synthetic_height.trendfill.px1.d2.n0.05.height--> |
| 1<!--n:value tried--> nm | 4<!--n:value tried--> nm | 16.0<!--m:synthetic_height.px1.d4.w_px--> px | 1.00<!--m:synthetic_height.px1.d4.n0.05.peak--> | 0.53<!--m:synthetic_height.trendfill.px1.d4.n0.05.bg_loss--> | – |
| 1<!--n:value tried--> nm | 8<!--n:value tried--> nm | 23.3<!--m:synthetic_height.px1.d8.w_px--> px | 1.00<!--m:synthetic_height.px1.d8.n0.05.peak--> | 0.84<!--m:synthetic_height.trendfill.px1.d8.n0.05.bg_loss--> | – |
| 2<!--n:value tried--> nm | 2<!--n:value tried--> nm | 5.6<!--m:synthetic_height.px2.d2.w_px--> px | 0.99<!--m:synthetic_height.px2.d2.n0.05.peak--> | 0.00<!--m:synthetic_height.trendfill.px2.d2.n0.05.bg_loss--> | 1.03<!--m:synthetic_height.trendfill.px2.d2.n0.05.height--> |
| 2<!--n:value tried--> nm | 4<!--n:value tried--> nm | 8.0<!--m:synthetic_height.px2.d4.w_px--> px | 1.00<!--m:synthetic_height.px2.d4.n0.05.peak--> | 0.00<!--m:synthetic_height.trendfill.px2.d4.n0.05.bg_loss--> | 1.02<!--m:synthetic_height.trendfill.px2.d4.n0.05.height--> |
| 2<!--n:value tried--> nm | 8<!--n:value tried--> nm | 11.7<!--m:synthetic_height.px2.d8.w_px--> px | 1.00<!--m:synthetic_height.px2.d8.n0.05.peak--> | 0.00<!--m:synthetic_height.trendfill.px2.d8.n0.05.bg_loss--> | 1.01<!--m:synthetic_height.trendfill.px2.d8.n0.05.height--> |
| 5<!--n:value tried--> nm | 2<!--n:value tried--> nm | 2.2<!--m:synthetic_height.px5.d2.w_px--> px | 0.96<!--m:synthetic_height.px5.d2.n0.05.peak--> | 0.01<!--m:synthetic_height.trendfill.px5.d2.n0.05.bg_loss--> | 0.96<!--m:synthetic_height.trendfill.px5.d2.n0.05.height--> |
| 5<!--n:value tried--> nm | 4<!--n:value tried--> nm | 3.2<!--m:synthetic_height.px5.d4.w_px--> px | 0.98<!--m:synthetic_height.px5.d4.n0.05.peak--> | 0.00<!--m:synthetic_height.trendfill.px5.d4.n0.05.bg_loss--> | 0.99<!--m:synthetic_height.trendfill.px5.d4.n0.05.height--> |
| 5<!--n:value tried--> nm | 8<!--n:value tried--> nm | 4.7<!--m:synthetic_height.px5.d8.w_px--> px | 0.99<!--m:synthetic_height.px5.d8.n0.05.peak--> | 0.00<!--m:synthetic_height.trendfill.px5.d8.n0.05.bg_loss--> | 1.00<!--m:synthetic_height.trendfill.px5.d8.n0.05.height--> |
| 10<!--n:value tried--> nm | 2<!--n:value tried--> nm | 1.1<!--m:synthetic_height.px10.d2.w_px--> px | 0.85<!--m:synthetic_height.px10.d2.n0.05.peak--> | 0.01<!--m:synthetic_height.trendfill.px10.d2.n0.05.bg_loss--> | – |
| 10<!--n:value tried--> nm | 4<!--n:value tried--> nm | 1.6<!--m:synthetic_height.px10.d4.w_px--> px | 0.93<!--m:synthetic_height.px10.d4.n0.05.peak--> | 0.00<!--m:synthetic_height.trendfill.px10.d4.n0.05.bg_loss--> | 0.89<!--m:synthetic_height.trendfill.px10.d4.n0.05.height--> |
| 10<!--n:value tried--> nm | 8<!--n:value tried--> nm | 2.3<!--m:synthetic_height.px10.d8.w_px--> px | 0.97<!--m:synthetic_height.px10.d8.n0.05.peak--> | 0.00<!--m:synthetic_height.trendfill.px10.d8.n0.05.bg_loss--> | 0.97<!--m:synthetic_height.trendfill.px10.d8.n0.05.height--> |

A dash marks a run whose traced lines do not follow the fibers, so their
height samples are not a height of the fiber. At 1<!--n:value tried--> nm pixels with $D$ = 4<!--n:value tried--> and
8<!--n:value tried--> nm the calibrated fibers are hollowed, and the traced lines loop inside them or
miss them; at 10<!--n:value tried--> nm pixels the 2<!--n:value tried--> nm fibers are visible in the calibrated image but
traced over only 0.09<!--m:synthetic_height.trendfill.px10.d2.n0.05.traced--> of their length (both viewed on the calibrated images).

Over all three methods and both noise levels: at 2<!--n:value tried--> nm pixels, where the fibers
span 5.6<!--m:synthetic_height.px2.d2.w_px-->–11.7<!--m:synthetic_height.px2.d8.w_px--> px (the bundled scans' fibers span 7.6<!--m:zoomed_background.hplantTOC.width_px-->–8.6<!--m:zoomed_background.NDTOC.width_px--> px, §1.8), calibration
removed between −0.01<!--m:synthetic_height.px2.removed_range[0]--> and 0.04<!--m:synthetic_height.px2.removed_range[1]--> of the height and the reported height was
0.98–1.05<!--m:synthetic_height.px2.height_range--> of it. At 5<!--n:value tried--> and 10<!--n:value tried--> nm pixels calibration removed at most 0.01<!--m:synthetic_height.coarse.removed_max-->; there
the pixel grid limits the height, showing 0.96–0.99<!--m:synthetic_height.px5.peak_range--> of it at 5<!--n:value tried--> nm and
0.85–0.97<!--m:synthetic_height.px10.peak_range--> at 10<!--n:value tried--> nm, because the narrow top of the fiber falls between pixel
centres. At 1<!--n:value tried--> nm pixels every method removed part of the fibers (ranges over
$D$, at 0.05<!--n:value tried--> and 0.2<!--n:value tried--> nm noise): `trendfill` 0.13–0.84<!--m:synthetic_height.px1.trendfill.n0.05.removed_range--> and 0.70–0.95<!--m:synthetic_height.px1.trendfill.n0.2.removed_range-->, `tophat`
0.08–0.52<!--m:synthetic_height.px1.tophat.n0.05.removed_range--> and 0.10–0.55<!--m:synthetic_height.px1.tophat.n0.2.removed_range-->, `spline1d` 0.01–0.46<!--m:synthetic_height.px1.spline1d.n0.05.removed_range--> and 0.38–0.91<!--m:synthetic_height.px1.spline1d.n0.2.removed_range-->. How `background_warnings` fared on these runs is
in §1.10.

### 1.10 Predicted and measured background warnings

`background_warnings` (`afm_nanofiber_analyzer/pipeline.py`) raises two kinds of warning. Three
compare the apparent width with the limits of §1.8 and so predict a loss:
`element_small`, `flank_step_low` and `width_unchecked`. Two measure the
calibrated image. `relief_absorbed` fires when, on the fiber mask, 0.1<!--c:afm_nanofiber_analyzer/pipeline.py::_MAX_ABSORBED_FRACTION--> or more
of the relief the input showed was subtracted as background standing above the
background beside the mask (within 2<!--c:afm_nanofiber_analyzer/pipeline.py::_ABSORBED_RING_WIDTHS--> apparent widths of it, averaged over 3<!--c:afm_nanofiber_analyzer/pipeline.py::_ABSORBED_SMOOTH_WIDTHS--> widths);
`width_unmeasured` fires when no apparent width could be measured for most
components, so that no other check could run. The two lengths and the limit
were chosen by looking at the runs below, so these runs served as a development
set rather than an independent test.

A run counts as losing height when it lost more than 0.1<!--n:definition--> of it and as sound when
it lost less than 0.03<!--n:definition-->:

| Runs | Losing height | Sound | Predicted: caught | Predicted: on sound runs | Measured: caught | Measured: on sound runs | Either: caught | Either: on sound runs |
|---|---|---|---|---|---|---|---|---|
| Known-height fibers at 23<!--n:value tried-->° (§1.9) | 13<!--m:synthetic_height.lossy--> | 54<!--m:synthetic_height.sound--> | 7<!--m:synthetic_height.predicted.caught--> | 13<!--m:synthetic_height.predicted.false--> | 12<!--m:synthetic_height.measured.caught--> | 0<!--m:synthetic_height.measured.false--> | 13<!--m:synthetic_height.any.caught--> | 13<!--m:synthetic_height.any.false--> |
| The same at 0.05<!--n:value tried--> nm noise in four orientations | 18<!--m:synthetic_height_orientation.lossy--> | 111<!--m:synthetic_height_orientation.sound--> | 8<!--m:synthetic_height_orientation.predicted.caught--> | 21<!--m:synthetic_height_orientation.predicted.false--> | 17<!--m:synthetic_height_orientation.measured.caught--> | 1<!--m:synthetic_height_orientation.measured.false--> | 18<!--m:synthetic_height_orientation.any.caught--> | 22<!--m:synthetic_height_orientation.any.false--> |
| Zoomed bundled scans (§1.8) | 51<!--m:zoomed_background.tally.lossy--> | 26<!--m:zoomed_background.tally.sound--> | 22<!--m:zoomed_background.tally.predicted.caught--> | 3<!--m:zoomed_background.tally.predicted.false--> | 43<!--m:zoomed_background.tally.measured.caught--> | 1<!--m:zoomed_background.tally.measured.false--> | 44<!--m:zoomed_background.tally.any.caught--> | 4<!--m:zoomed_background.tally.any.false--> |

The four orientations are 0<!--n:value tried-->, 23<!--n:value tried-->, 45<!--n:value tried--> and 90<!--n:value tried-->° to the scan lines (experiment
synthetic_height_orientation). The measured warnings flagged 1<!--m:synthetic_height_orientation.measured.false_axis_parallel--> sound
run there, with its fibers parallel to an image axis: 90<!--n:value tried-->° at 1<!--n:value tried--> nm pixels, with
`spline1d`, flagged because no width could be measured. Rendered, the
calibrated fibers keep their height, but the traced lines break into loops and
fragments inside them, so the warning that no width could be measured is true
there although the trouble lies after calibration.

### 1.11 Scan-line offsets under `tophat`

`tophat` removes less of the height offsets between scan lines than `trendfill`.
The step between adjacent scan lines was measured as the median absolute
difference between the median heights of adjacent rows, each row's median taken
over its lowest 60<!--n:definition--> % of pixels so that the fibers stay out of it, after a
least-squares plane is removed (experiment line_steps):

| Scan | Raw | `trendfill` | `tophat` |
|---|---|---|---|
| higher-plant TOC | 0.020<!--m:line_steps.hplantTOC.raw_nm--> nm | 0.004<!--m:line_steps.hplantTOC.trendfill_nm--> nm | 0.019<!--m:line_steps.hplantTOC.tophat_nm--> nm |
| tunicate CNF | 0.044<!--m:line_steps.tunicate.raw_nm--> nm | 0.005<!--m:line_steps.tunicate.trendfill_nm--> nm | 0.013<!--m:line_steps.tunicate.tophat_nm--> nm |
| Bruker NDTOC | 0.042<!--m:line_steps.NDTOC.raw_nm--> nm | 0.007<!--m:line_steps.NDTOC.trendfill_nm--> nm | 0.021<!--m:line_steps.NDTOC.tophat_nm--> nm |

`trendfill` left 0.11<!--m:line_steps.trendfill.over_raw_range[0]-->–0.20<!--m:line_steps.trendfill.over_raw_range[1]--> of the raw step and `tophat` 0.29<!--m:line_steps.tophat.over_raw_range[0]-->–0.95<!--m:line_steps.tophat.over_raw_range[1]-->,
2.6<!--m:line_steps.tophat_over_trendfill_range[0]-->–4.7<!--m:line_steps.tophat_over_trendfill_range[1]--> times as much as `trendfill`. Rendered with the contrast set on the
background, the `tophat` images of all three scans carry the horizontal stripes
of the raw scans, and a dark band across the tunicate scan that `trendfill`
removes is left by `tophat`. `background_warnings` suggests `tophat` when
`trendfill` or `spline1d` loses fiber height (§1.8), so following that
suggestion keeps the fibers' height at the cost of these stripes.

### 1.12 Narrow fibers along the scan axes

A fiber narrower than `noise_detect_factor` pixels that runs along a scan axis
is marked by the background fiber mask only through the object its short marks
form ([Analysis algorithms](algorithms.md) §1.3, Step 1<!--n:label-->), and
whether a single scan line sees a flat crest depends on where the fiber's axis
falls on the pixel grid. Straight fibers were therefore drawn at angles of
0<!--n:value tried-->, 1<!--n:value tried-->, 3<!--n:value tried-->, 10<!--n:value tried-->, 23<!--n:value tried-->, 45<!--n:value tried--> and 90<!--n:value tried-->° to the scan lines, each with its axis on the boundary between two
pixels, a quarter of a pixel off it and on a pixel centre (experiment
narrow_axis_fibers). Each scan holds three fibers point-sampled from a cylinder
dilated by a spherical apex of radius 15<!--n:value tried--> nm, on 320<!--n:value tried--> × 320<!--n:value tried--> px with a plane tilt
and 0.05<!--n:value tried--> or 0.2<!--n:value tried--> nm pixel noise: cylinders of diameter 4<!--n:value tried--> and 8<!--n:value tried--> nm at 5<!--n:value tried--> nm pixels
(apparent widths 3.2<!--m:narrow_axis_fibers.px5.d4.width_px--> and 4.7<!--m:narrow_axis_fibers.px5.d8.width_px--> px) and 2<!--n:value tried--> nm at 2<!--n:value tried--> nm pixels (5.6<!--m:narrow_axis_fibers.px2.d2.width_px--> px).
Over every angle, position, fiber and noise level, the fiber mask covered at
least 1.00<!--m:narrow_axis_fibers.mask_min--> of the pixels on the fibers' axes with both methods that use it,
and the median calibrated height on the axes was at least 0.985<!--m:narrow_axis_fibers.trendfill.height_min--> of the true
height with `trendfill` and 0.950<!--m:narrow_axis_fibers.spline1d.height_min--> with `spline1d`.

### 1.13 Knots of the `spline1d` smoothing spline

`spline1d` fills its holes through pandas' `interpolate(method='spline')`,
which builds one `scipy.interpolate.UnivariateSpline` per row (column). No
smoothing factor `s` is passed, so scipy's default applies: the number of
valid samples in the row. scipy adds interior knots until the sum of squared
deviations at the valid samples is at most `s`. So when 1<!--n:count--> polynomial over the whole
row deviates from them by a root mean square of at most 1<!--n:definition--> nm, no interior
knot is placed and that polynomial (of degree 2<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spline1d_degree--> at the default) is fitted
by least squares. Whether knots enter is decided by the size of the
deviations with heights measured in nm.

Every test input was calibrated by `spline1d` at the defaults, and the splines
pandas built were recorded (experiment spline1d_spline_knots).

| Input | Rows filled by a spline | Rows with no interior knot | Most interior knots | Largest root-mean-square deviation (nm) |
|---|---|---|---|---|
| tunicate CNF | 1023<!--m:spline1d_spline_knots.tunicate.spline_rows--> | 1023<!--m:spline1d_spline_knots.tunicate.no_interior_knot_rows--> | 0<!--m:spline1d_spline_knots.tunicate.max_interior_knots--> | 0.810<!--m:spline1d_spline_knots.tunicate.max_rms_residual_nm--> |
| higher-plant TOC | 1023<!--m:spline1d_spline_knots.hplantTOC.spline_rows--> | 1023<!--m:spline1d_spline_knots.hplantTOC.no_interior_knot_rows--> | 0<!--m:spline1d_spline_knots.hplantTOC.max_interior_knots--> | 0.142<!--m:spline1d_spline_knots.hplantTOC.max_rms_residual_nm--> |
| Bruker NDTOC | 1023<!--m:spline1d_spline_knots.NDTOC.spline_rows--> | 1023<!--m:spline1d_spline_knots.NDTOC.no_interior_knot_rows--> | 0<!--m:spline1d_spline_knots.NDTOC.max_interior_knots--> | 0.381<!--m:spline1d_spline_knots.NDTOC.max_rms_residual_nm--> |

On every input, no row filled by a spline had an interior knot: on these
inputs, the `spline1d` fill is a least-squares polynomial of degree 2<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spline1d_degree--> fitted
to each row.

## 2. Binarization

See [Analysis algorithms](algorithms.md) §2.

### 2.1 The edge map of the linearity filter

Up to 1.0.0 the edge map was built from the whole mask inside the bounding box.
On all 3<!--m:hough_edge_map.identical--> bundled scans the final binarized mask is bit-identical either way
(experiment hough_edge_map).

### 2.2 Ridge recovery

On the tunicate scan 99.8<!--m:ridge_hysteresis.ridge.far_below_low_percent--> % of the pixels at least 10<!--n:value tried--> px from the
binarized mask lie below the low level of the hysteresis on the ridge response
(experiment ridge_hysteresis).

### 2.3 Closing

The closing joins mask components across gaps of up to
2<!--m:closing_gaps.thick3.largest_gap_joined_px--> px when they are at least 3<!--n:value tried--> px thick; it joins no gap between lines 1<!--n:value tried--> px
thick (0<!--m:closing_gaps.thick1.gaps_joined--> of 3<!--n:count--> gaps tried; experiment closing_gaps).

### 2.4 The local threshold

Binarizing with the global threshold alone, everything else at the defaults,
changes the masks as follows (experiment local_threshold). The mean mask width
is the area of the final mask over the length of the final skeleton; the two
heights are medians, as a percentage of the highest height within 3<!--n:definition--> px.

| Scan | Mean mask width, global alone → both (px) | Mask components | Branch points of the final skeleton | Height of the pixels the local threshold removes / keeps (%) |
|---|---|---|---|---|
| tunicate CNF | 15.6<!--m:local_threshold.tunicate.global.mask_width_px--> → 10.1<!--m:local_threshold.tunicate.both.mask_width_px--> | 1<!--m:local_threshold.tunicate.global.mask_components--> → 11<!--m:local_threshold.tunicate.both.mask_components--> | 69<!--m:local_threshold.tunicate.global.branch_points--> → 33<!--m:local_threshold.tunicate.both.branch_points--> | 25<!--m:local_threshold.tunicate.removed_percent_of_crest--> / 83<!--m:local_threshold.tunicate.kept_percent_of_crest--> |
| higher-plant TOC | 12.6<!--m:local_threshold.hplantTOC.global.mask_width_px--> → 8.9<!--m:local_threshold.hplantTOC.both.mask_width_px--> | 8<!--m:local_threshold.hplantTOC.global.mask_components--> → 8<!--m:local_threshold.hplantTOC.both.mask_components--> | 6<!--m:local_threshold.hplantTOC.global.branch_points--> → 5<!--m:local_threshold.hplantTOC.both.branch_points--> | 34<!--m:local_threshold.hplantTOC.removed_percent_of_crest--> / 75<!--m:local_threshold.hplantTOC.kept_percent_of_crest--> |
| Bruker NDTOC | 12.9<!--m:local_threshold.NDTOC.global.mask_width_px--> → 9.5<!--m:local_threshold.NDTOC.both.mask_width_px--> | 22<!--m:local_threshold.NDTOC.global.mask_components--> → 24<!--m:local_threshold.NDTOC.both.mask_components--> | 156<!--m:local_threshold.NDTOC.global.branch_points--> → 75<!--m:local_threshold.NDTOC.both.branch_points--> | 35<!--m:local_threshold.NDTOC.removed_percent_of_crest--> / 72<!--m:local_threshold.NDTOC.kept_percent_of_crest--> |

Rendered over the height images of all 3<!--m:kink_reference.scans--> bundled scans, the pixels the local threshold removes are the
lower flanks of the fibers; where a fiber lies alone, the only effect is a
narrower mask. The joining described next was seen on the tunicate and Bruker
scans, where fibers run close together or over a textured background. With the global
threshold alone, two fibers running close together joined through their flanks
into one component and the skeleton ran between them; on the tunicate scan the
whole network formed a single component. On the Bruker scan, the worm-like
texture of the background touched the fibers' flanks, joined their masks, and
left side branches on the skeleton; with the local threshold those patches came
apart from the fibers and the later filters of the binarization removed them.

### 2.5 The linearity filter

On the 3<!--m:linearity_filter.inputs--> test inputs (experiment linearity_filter), $s_{	ext{ratio}}$ reached
5.16<!--m:linearity_filter.s_ratio_max-->, and 154<!--m:linearity_filter.s_ratio_above_one--> components scored $s_{	ext{ratio}} > 1$. The filter removed
161<!--m:linearity_filter.removed_reaching_h_length--> components whose maximum Feret diameter reaches `h_length`; each was rendered over the
calibrated height image and judged by eye. Most were background texture,
particles and the scan-line glitches of the higher-plant scan, but 2<!--m:linearity_filter.removed_fiber_pieces-->
were pieces of real fibers: a short bent piece reaching the image border on the
tunicate scan, and a fiber end cut by the image border on the Bruker scan.

On a synthetic band along the rows (area 865<!--m:linearity_filter.band.horizontal.area--> pixels), Canny found
264<!--m:linearity_filter.band.horizontal.edge_pixels--> edge pixels in the bounding-box crop with the filter's one-pixel margin and
14<!--m:linearity_filter.band.horizontal.edge_pixels_unpadded--> without it, all of those at the rounded ends; the score was
1.39<!--m:linearity_filter.band.horizontal.s_ratio-->, and the band was kept. The same band at 45<!--n:definition-->° (area 620<!--m:linearity_filter.band.diagonal.area--> pixels)
gave 364<!--m:linearity_filter.band.diagonal.edge_pixels--> edge pixels (356<!--m:linearity_filter.band.diagonal.edge_pixels_unpadded--> without the margin) and a score of
1.81<!--m:linearity_filter.band.diagonal.s_ratio--> and was kept.

The two straightest clearly visible fibers under 1000<!--n:literal in the quoted code--> px on the Bruker scan
(experiment linearity_axis_fibers) were analyzed as scanned and with the whole
scan rotated so that the principal axis of each fiber's component runs along
the columns and, turned a further 90<!--n:definition-->°, along the rows. The fifth column counts
the outline pixels lying on the sides of the bounding box, which Canny finds
only because of the margin. Where the filter tested them, it kept them:

| Fiber | View | Area (px) | Outline pixels | of which on the box's sides | $s_{	ext{ratio}}$ |
|---|---|---|---|---|---|
| first | as scanned, axis at 91.1<!--m:linearity_axis_fibers.a.original_axis_deg-->° | 871<!--m:linearity_axis_fibers.a.original.area--> | 300<!--m:linearity_axis_fibers.a.original.outline_px--> | 22<!--m:linearity_axis_fibers.a.original.outline_on_box_sides_px--> | 2.52<!--m:linearity_axis_fibers.a.original.s_ratio--> |
| second | as scanned, axis at 63.4<!--m:linearity_axis_fibers.b.original_axis_deg-->° | 482<!--m:linearity_axis_fibers.b.original.area--> | 177<!--m:linearity_axis_fibers.b.original.outline_px--> | 18<!--m:linearity_axis_fibers.b.original.outline_on_box_sides_px--> | 1.28<!--m:linearity_axis_fibers.b.original.s_ratio--> |
| second | along the columns | 574<!--m:linearity_axis_fibers.b.columns.area--> | 247<!--m:linearity_axis_fibers.b.columns.outline_px--> | 36<!--m:linearity_axis_fibers.b.columns.outline_on_box_sides_px--> | 1.83<!--m:linearity_axis_fibers.b.columns.s_ratio--> |
| second | along the rows | 685<!--m:linearity_axis_fibers.b.rows.area--> | 339<!--m:linearity_axis_fibers.b.rows.outline_px--> | 19<!--m:linearity_axis_fibers.b.rows.outline_on_box_sides_px--> | 3.16<!--m:linearity_axis_fibers.b.rows.s_ratio--> |

Rotated, the first fiber joined the background texture beside it, and its
component reached 1349<!--m:linearity_axis_fibers.a.columns.area--> and 1367<!--m:linearity_axis_fibers.a.rows.area--> px, which the filter does not test. Every view
of both fibers stayed in the final binarized mask (viewed on the calibrated
image). This is two fibers of one scan.

How far the verdict on a straight shape still depends on its angle was measured
on synthetic rods with round ends, drawn at every 5<!--n:value tried-->° from 0<!--n:value tried-->° to 90<!--n:value tried-->° with
3<!--n:value tried--> random sub-pixel placements each and passed alone through the filter
(experiment linearity_rotated_rods). The table gives how many of the
57<!--m:linearity_rotated_rods.placements--> placements of each rod were kept:

| Width (px) | 16<!--n:value tried--> px long | 20<!--n:value tried--> | 22<!--n:value tried--> | 24<!--n:value tried--> | 26<!--n:value tried--> | 28<!--n:value tried--> | 32<!--n:value tried--> | 40<!--n:value tried--> |
|---|---|---|---|---|---|---|---|---|
| 3<!--n:value tried--> | 0<!--m:linearity_rotated_rods.w3.l16.kept--> | 20<!--m:linearity_rotated_rods.w3.l20.kept--> | 46<!--m:linearity_rotated_rods.w3.l22.kept--> | 57<!--m:linearity_rotated_rods.w3.l24.kept--> | 57<!--m:linearity_rotated_rods.w3.l26.kept--> | 57<!--m:linearity_rotated_rods.w3.l28.kept--> | 57<!--m:linearity_rotated_rods.w3.l32.kept--> | 57<!--m:linearity_rotated_rods.w3.l40.kept--> |
| 5<!--n:value tried--> | 0<!--m:linearity_rotated_rods.w5.l16.kept--> | 12<!--m:linearity_rotated_rods.w5.l20.kept--> | 37<!--m:linearity_rotated_rods.w5.l22.kept--> | 52<!--m:linearity_rotated_rods.w5.l24.kept--> | 56<!--m:linearity_rotated_rods.w5.l26.kept--> | 57<!--m:linearity_rotated_rods.w5.l28.kept--> | 57<!--m:linearity_rotated_rods.w5.l32.kept--> | 57<!--m:linearity_rotated_rods.w5.l40.kept--> |
| 7<!--n:value tried--> | 0<!--m:linearity_rotated_rods.w7.l16.kept--> | 8<!--m:linearity_rotated_rods.w7.l20.kept--> | 22<!--m:linearity_rotated_rods.w7.l22.kept--> | 50<!--m:linearity_rotated_rods.w7.l24.kept--> | 56<!--m:linearity_rotated_rods.w7.l26.kept--> | 57<!--m:linearity_rotated_rods.w7.l28.kept--> | 57<!--m:linearity_rotated_rods.w7.l32.kept--> | 57<!--m:linearity_rotated_rods.w7.l40.kept--> |
| 9<!--n:value tried--> | 0<!--m:linearity_rotated_rods.w9.l16.kept--> | 5<!--m:linearity_rotated_rods.w9.l20.kept--> | 11<!--m:linearity_rotated_rods.w9.l22.kept--> | 30<!--m:linearity_rotated_rods.w9.l24.kept--> | 52<!--m:linearity_rotated_rods.w9.l26.kept--> | 57<!--m:linearity_rotated_rods.w9.l28.kept--> | 57<!--m:linearity_rotated_rods.w9.l32.kept--> | 57<!--m:linearity_rotated_rods.w9.l40.kept--> |

A rod was kept at every placement from 24<!--m:linearity_rotated_rods.w3.shortest_always_kept--> px long at a width of 3<!--n:value tried--> px and from
28<!--m:linearity_rotated_rods.w9.shortest_always_kept--> px at the other widths, and at none 16<!--m:linearity_rotated_rods.w9.longest_never_kept--> px long. In between, whether it was
kept depended on its angle and placement.

### 2.6 Components the linearity filter does not test

The linearity filter keeps components of 1000<!--n:literal in the quoted code--> pixels or more without testing them.
Each test input was filtered as the code does and with every component tested
(experiment linearity_large_exemption, which also records the wall times of
both runs):

| Input | Components of 1000<!--n:literal in the quoted code--> px or more | Of those, removed if tested |
|---|---|---|
| tunicate CNF | 9<!--m:linearity_large_exemption.tunicate.large_components--> | 0<!--m:linearity_large_exemption.tunicate.large_removed_if_tested--> |
| higher-plant TOC | 4<!--m:linearity_large_exemption.hplantTOC.large_components--> | 0<!--m:linearity_large_exemption.hplantTOC.large_removed_if_tested--> |
| Bruker NDTOC | 15<!--m:linearity_large_exemption.NDTOC.large_components--> | 0<!--m:linearity_large_exemption.NDTOC.large_removed_if_tested--> |
On no input would testing the large components have removed any of them, while
testing them made the filter take several times longer, and over ten times
longer on the tunicate scan, because the Hough transform of a large crop is slow. A large
non-linear object, such as a big contamination blob, is still kept untested.

### 2.7 The height filter

The height filter (`Segmenter.remove_low_component`) removes a component whose
maximum height is below `low_threshold` (default 1.8<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.low_threshold--> nm). It runs after the
other steps of binarization and sees only the components they left
(`Segmenter.__call__`). Each test input was analyzed at the defaults (experiment
low_threshold_removal), and every component the filter removed was rendered
over the calibrated height image (−0.5<!--n:display range--> to 3<!--n:display range--> nm) and judged by eye:

| Input | Components tested | Removed | Maximum height of the removed (nm) | Lowest maximum kept (nm) |
|---|---|---|---|---|
| tunicate CNF | 22<!--m:low_threshold_removal.tunicate.tested--> | 5<!--m:low_threshold_removal.tunicate.removed--> | 0.69–1.02<!--m:low_threshold_removal.tunicate.removed_max_nm--> | 2.29<!--m:low_threshold_removal.tunicate.kept_lowest_max_nm--> |
| higher-plant TOC | 15<!--m:low_threshold_removal.hplantTOC.tested--> | 7<!--m:low_threshold_removal.hplantTOC.removed--> | 0.65–1.67<!--m:low_threshold_removal.hplantTOC.removed_max_nm--> | 1.83<!--m:low_threshold_removal.hplantTOC.kept_lowest_max_nm--> |
| Bruker NDTOC | 198<!--m:low_threshold_removal.NDTOC.tested--> | 171<!--m:low_threshold_removal.NDTOC.removed--> | 0.72–1.80<!--m:low_threshold_removal.NDTOC.removed_max_nm--> | 2.16<!--m:low_threshold_removal.NDTOC.kept_lowest_max_nm--> |

No later step put a removed component back. On the tunicate scan, 2<!--m:low_threshold_removal.tunicate.removed.fibril--> of the
removed components are thin strands, which the authors judged to be fibrils,
most likely peeled from the thicker ones during fibrillation; 2<!--m:low_threshold_removal.tunicate.removed.line--> lie along
one scan line (a streak), and 1<!--m:low_threshold_removal.tunicate.removed.unclear--> at the image border could not be told. On
the higher-plant scan, 5<!--m:low_threshold_removal.hplantTOC.removed.fibril--> are thin strands the authors judged to be fibrils of
the same kind, 1<!--m:low_threshold_removal.hplantTOC.removed.line--> is a piece of the scan-line glitch, and 1<!--m:low_threshold_removal.hplantTOC.removed.unclear-->, at the image
border, is probably a fibril but could not be told for certain. On the Bruker scan the removed components are pieces of a network of low
strands that covers the background, which the authors judged to be mostly
peeled fibrils. At the default, the analysis therefore measures the main,
thicker fibrils and leaves the thin peeled ones out. On the higher-plant scan
the threshold falls among fibrils: the lowest kept component, a fibril, reaches
1.83<!--m:low_threshold_removal.hplantTOC.kept_lowest_max_nm--> nm, and the removed strands reach 1.67<!--m:low_threshold_removal.hplantTOC.removed_max_nm[1]--> nm.

The kept components whose maximum is below 2.6<!--c:scripts/measure_docs.py::LOW_THRESHOLD_KEPT_LOW_NM--> nm were rendered as well:
1<!--m:low_threshold_removal.tunicate.kept_below_limit.fibril--> on the tunicate scan, a short fibril piece between crossings in the
tangle; 3<!--m:low_threshold_removal.hplantTOC.kept_below_limit.fibril--> fibrils on the higher-plant scan; and on the Bruker scan 4<!--m:low_threshold_removal.NDTOC.kept_below_limit.fibril-->
fibrils and 3<!--m:low_threshold_removal.NDTOC.kept_below_limit.particle--> pieces of the low network, each carrying a bright particle.
The filter reads each component's maximum, so a particle on a low strand keeps
the strand.

The same experiment analyzed the inputs with `low_threshold` switched off. On
the tunicate scan every removed component was then kept: the 2<!--m:low_threshold_removal.tunicate.off.kept.fibril--> fibril
strands, the 2<!--m:low_threshold_removal.tunicate.off.kept.line--> streak pieces and the 1<!--m:low_threshold_removal.tunicate.off.kept.unclear--> unclear component; on the
higher-plant scan likewise the 5<!--m:low_threshold_removal.hplantTOC.off.kept.fibril--> fibril strands, the 1<!--m:low_threshold_removal.hplantTOC.off.kept.line--> glitch piece and
the 1<!--m:low_threshold_removal.hplantTOC.off.kept.unclear--> unclear component. Within the fibers the default keeps, the skeleton
and its branch points barely changed:

| Input | Skeleton pixels | of which changed | Branch points | of which changed |
|---|---|---|---|---|
| tunicate CNF | 8068<!--m:low_threshold_removal.tunicate.off.skeleton_px--> | 0<!--m:low_threshold_removal.tunicate.off.skeleton_px_changed--> | 33<!--m:low_threshold_removal.tunicate.off.branch_points--> | 0<!--m:low_threshold_removal.tunicate.off.branch_points_changed--> |
| higher-plant TOC | 1903<!--m:low_threshold_removal.hplantTOC.off.skeleton_px--> | 0<!--m:low_threshold_removal.hplantTOC.off.skeleton_px_changed--> | 4<!--m:low_threshold_removal.hplantTOC.off.branch_points--> | 0<!--m:low_threshold_removal.hplantTOC.off.branch_points_changed--> |
| Bruker NDTOC | 9139<!--m:low_threshold_removal.NDTOC.off.skeleton_px--> | 6<!--m:low_threshold_removal.NDTOC.off.skeleton_px_changed--> | 71<!--m:low_threshold_removal.NDTOC.off.branch_points--> | 0<!--m:low_threshold_removal.NDTOC.off.branch_points_changed--> |

Of the pieces of 20<!--n:definition--> px or more kept only with the filter off, 0<!--m:low_threshold_removal.tunicate.off.attached--> on the tunicate
scan, 0<!--m:low_threshold_removal.hplantTOC.off.attached--> on the higher-plant scan and 1<!--m:low_threshold_removal.NDTOC.off.attached--> on the Bruker scan touch a fiber
the default keeps. The Bruker one is a low strand continuing the end of a kept
fiber, and the 6<!--m:low_threshold_removal.NDTOC.off.skeleton_px_changed--> changed pixels are there: the fiber is traced longer, no branch
point appears, and no kept fiber is cut.

Lowering `low_threshold` therefore adds the thin fibrils that the earlier steps
of binarization left as components, together with scan-line streaks and glitch
pieces, which are then measured as fibers and have to be excluded by hand in
GUI04. A strand joined end to end to a kept fiber, as on the Bruker scan, is part
of that fiber's track, so it can only be excluded together with the fiber. The
height filter cannot bring back strands the earlier steps removed.

### 2.8 The shortest fiber the analysis keeps

`measure.length_floor_nm` takes the floor of a bundle as
$\max(\texttt{h\_length},\ \texttt{area\_min} / W)$ pixels at its larger pixel
size, with $W$ the bundle's median apparent width. GUI03 warns when the
bundles pooled in one group have different floors. To check the floor, straight synthetic fibers 12<!--n:value tried--> to
56<!--n:value tried--> px long were drawn at every 10<!--n:value tried-->° from 0<!--n:value tried-->° to 90<!--n:value tried-->° with 3<!--c:scripts/measure_docs.py::len(LENGTH_FLOOR_OFFSETS_PX)--> sub-pixel offsets, 30<!--m:length_floor_completeness.fibers_per_scan--> fibers
per scan, at 0.05<!--n:value tried--> nm pixel noise on the fiber and background of the kink sweep, and
analyzed at the defaults (experiment length_floor_completeness):

| Measured $W$ (px) | Floor (px) | Kept at every placement from (px) | Longest with a loss (px) | Lost at or above the floor | Longest measured below the floor (px) |
|---|---|---|---|---|---|
| 2.0<!--m:length_floor_completeness.w3.measured_width_px--> | 50.0<!--m:length_floor_completeness.w3.floor_px--> | 48<!--m:length_floor_completeness.w3.shortest_always_kept_px--> | 46<!--m:length_floor_completeness.w3.longest_with_loss_px--> | 0<!--m:length_floor_completeness.w3.lost_at_or_above_floor--> | 78<!--m:length_floor_completeness.w3.longest_measured_below_floor_px--> |
| 2.75<!--m:length_floor_completeness.w4.measured_width_px--> | 36.4<!--m:length_floor_completeness.w4.floor_px--> | 30<!--m:length_floor_completeness.w4.shortest_always_kept_px--> | 28<!--m:length_floor_completeness.w4.longest_with_loss_px--> | 0<!--m:length_floor_completeness.w4.lost_at_or_above_floor--> | 90<!--m:length_floor_completeness.w4.longest_measured_below_floor_px--> |
| 3.5<!--m:length_floor_completeness.w5.measured_width_px--> | 28.6<!--m:length_floor_completeness.w5.floor_px--> | 22<!--m:length_floor_completeness.w5.shortest_always_kept_px--> | 20<!--m:length_floor_completeness.w5.longest_with_loss_px--> | 0<!--m:length_floor_completeness.w5.lost_at_or_above_floor--> | 53<!--m:length_floor_completeness.w5.longest_measured_below_floor_px--> |
| 4.5<!--m:length_floor_completeness.w6.5.measured_width_px--> | 22.2<!--m:length_floor_completeness.w6.5.floor_px--> | 18<!--m:length_floor_completeness.w6.5.shortest_always_kept_px--> | 16<!--m:length_floor_completeness.w6.5.longest_with_loss_px--> | 0<!--m:length_floor_completeness.w6.5.lost_at_or_above_floor--> | 32<!--m:length_floor_completeness.w6.5.longest_measured_below_floor_px--> |
| 5.75<!--m:length_floor_completeness.w8.measured_width_px--> | 20.0<!--m:length_floor_completeness.w8.floor_px--> | 18<!--m:length_floor_completeness.w8.shortest_always_kept_px--> | 16<!--m:length_floor_completeness.w8.longest_with_loss_px--> | 0<!--m:length_floor_completeness.w8.lost_at_or_above_floor--> | 21<!--m:length_floor_completeness.w8.longest_measured_below_floor_px--> |
| 8.6<!--m:length_floor_completeness.w12.measured_width_px--> | 20.0<!--m:length_floor_completeness.w12.floor_px--> | 18<!--m:length_floor_completeness.w12.shortest_always_kept_px--> | 16<!--m:length_floor_completeness.w12.longest_with_loss_px--> | 0<!--m:length_floor_completeness.w12.lost_at_or_above_floor--> | 21<!--m:length_floor_completeness.w12.longest_measured_below_floor_px--> |

"Kept at every placement from" is the shortest length from which every longer
fiber was kept too. A fiber counts as kept when a traced centerline lies on its
axis over more than half of the centerline's points. No fiber at or above the floor was lost, and on
every setting some fiber shorter than the floor was. Rendered over the calibrated
image, the scans at the floor of the $W$ = 2.0<!--m:length_floor_completeness.w3.measured_width_px--> and 3.5<!--m:length_floor_completeness.w5.measured_width_px--> px settings carry a
centerline on every fiber, and the fibers marked lost in shorter scans are
visible in the image and carry none.

The floor is compared with measured lengths, and a fiber drawn shorter than the
floor can measure longer than it, as the last column shows. Rendered, the
longest of these at $W$ = 2.75<!--m:length_floor_completeness.w4.measured_width_px--> and 3.5<!--m:length_floor_completeness.w5.measured_width_px--> px are fibers whose centerline runs on from
one end along the background texture. Such a fiber passes the floor in a bundle
that keeps it. This experiment covers straight fibers of one height at one noise
level, every fiber of a scan having the same width; a fiber narrower than a
bundle's median width can have a longer floor of its own than the one the bundle
reports.

## 3. Skeletonization

See [Analysis algorithms](algorithms.md) §3.

### 3.1 Thinning at the image border

On the bundled scans, without the replicated border, the last 5<!--n:definition--> points of
tracks that run off the image lie a median 3.9<!--m:border_drift.plain.end_median_px--> px from the height crest along
their normal, against 0.9<!--m:border_drift.plain.middle_median_px--> px in the middle of fibers; with it, the ends lie
1.1<!--m:border_drift.padded.end_median_px--> px from the crest (experiment border_drift). On all 3<!--m:border_padding.identical_inside_band--> bundled scans the
skeleton outside a 12<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_BORDER_PAD--> px border band was identical with and without the
correction (experiment border_padding), but that is not a guarantee.

### 3.2 `bp_height` against the fiber heights

The default `bp_height` of 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.bp_height--> nm lies above the median height under the
skeleton on every bundled scan (1.7<!--m:bg_stats.hplantTOC.skeleton_height_median_nm--> to 7.9<!--m:bg_stats.tunicate.skeleton_height_median_nm--> nm, §1.1). At the branch points of
the first skeleton (experiment branch_pruning) the median height is 9.2<!--m:branch_pruning.tunicate.bp_height_median_nm--> nm on
the tunicate scan, where 41<!--m:branch_pruning.tunicate.bp_at_or_above_percent--> % of the branch points reach `bp_height`. On the other
scans none does (median 1.8<!--m:branch_pruning.hplantTOC.bp_height_median_nm--> nm on the higher-plant scan, 2.0<!--m:branch_pruning.NDTOC.bp_height_median_nm--> nm on the Bruker
scan): every branch point is low, and
the split by height does nothing there.

Rendered on the tunicate height image, the branch points at or above `bp_height`
lie where two fibers cross or one joins another, where the heights of two
overlapping fibers add up. The branch points below it include crossings and
junctions as well, for instance of the thinner fibers in the tangle at the
bottom of the scan, so on this scan a low branch point is not a sign of a
spurious branch.

The height-gated pruning changes the final skeleton only a little. Skipping it
changes 1<!--m:branch_pruning.tunicate.skipped.final_changed_pixels--> of 8077<!--m:branch_pruning.tunicate.final_pixels--> skeleton pixels on the tunicate scan,
10<!--m:branch_pruning.hplantTOC.skipped.final_changed_pixels--> of 1908<!--m:branch_pruning.hplantTOC.final_pixels--> on the higher-plant scan and 194<!--m:branch_pruning.NDTOC.skipped.final_changed_pixels--> of 9195<!--m:branch_pruning.NDTOC.final_pixels--> on the Bruker scan. Most of
the short branches it removes are removed again by the spur pruning of
[Analysis algorithms](algorithms.md) §3.5, which judges by length alone: with
the spur pruning switched off, skipping the height-gated pruning changes
133<!--m:branch_pruning.tunicate.spurs_off.skipped.final_changed_pixels-->, 154<!--m:branch_pruning.hplantTOC.spurs_off.skipped.final_changed_pixels--> and 966<!--m:branch_pruning.NDTOC.spurs_off.skipped.final_changed_pixels--> pixels on the same three scans.

Rendered on the calibrated height image, the pixels that skipping the step adds
were of three kinds: one-pixel steps at a corner of a line; lines running on
past a fiber's end onto ground lower than the fiber, or ends curling into hooks;
and short branches growing from a branch point. The short branches lead to faint streaks
or small bumps, which the image does not show to be fibers or not.

Treating every branch point as low changes 0<!--m:branch_pruning.tunicate.all_low.final_changed_pixels-->, 0<!--m:branch_pruning.hplantTOC.all_low.final_changed_pixels--> and 0<!--m:branch_pruning.NDTOC.all_low.final_changed_pixels--> pixels of the final
skeleton on the three scans. Only the tunicate scan has high branch points, and
the branches kept there by height do not remain in the final skeleton either. At the
default settings, then, what shows in the result is the pruning around low
branch points, not the split by height.

### 3.3 Loop enclosures

On the bundled scans each loop left by an interior hole of the mask puts 1<!--m:loop_candidates.all.branch_points_range[0]--> to
4<!--m:loop_candidates.all.branch_points_range[1]--> branch points on its ring. Of the 19<!--m:loop_candidates.candidates--> enclosures small enough to qualify
for filling, judged by eye on the height image, 8<!--m:loop_candidates.fiber.count--> lie in a fiber, 9<!--m:loop_candidates.crossing.count--> at a crossing,
and 1<!--m:loop_candidates.gap.count--> on the tunicate scan is a sliver enclosed by two distinct fibers, which run
side by side with a groove between them and touch at both ends; the remaining
1<!--m:loop_candidates.particle.count--> lies inside a particle at the end of a faint strand on the Bruker scan. The median
interior height is 83<!--m:loop_candidates.all.ratio_percent_range[0]-->–105<!--m:loop_candidates.all.ratio_percent_range[1]--> % of the surrounding ridge's median for every one of
them, and the sliver's 83<!--m:loop_candidates.gap.ratio_percent_range[0]--> % lies inside that range, just above a loop artefact inside a fiber (experiment loop_candidates), so no
threshold on this ratio fills every loop artefact and keeps the sliver. The sliver
is filled too, and, rendered, the two fibers are joined into one line running down
the groove. More such slivers were built synthetically (§3.4).

### 3.4 Two fibers enclosing a sliver

On 24<!--m:loop_sliver.scans--> synthetic scans of two straight fibers that part into a lens-shaped
gap and rejoin (Gaussian sections 4<!--n:value tried--> nm high with standard deviations of 1.5<!--n:value tried-->, 2<!--n:value tried-->
and 3<!--n:value tried--> px, gaps of 4<!--n:value tried--> to 12<!--n:value tried--> px; experiment loop_sliver), 4<!--m:loop_sliver.candidates--> enclosures were small
enough for `collapse_skeleton_loops` to consider. Their median interior height
was 63<!--m:loop_sliver.ratio_percent_range[0]-->–98<!--m:loop_sliver.ratio_percent_range[1]--> % of the surrounding ridge's, because the flanks of two close
fibers overlap, so all 4<!--m:loop_sliver.filled--> passed the 0.3<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_LOOP_HEIGHT_RATIO--> guard and were filled; rendered,
the two fibers were then joined into one line running down the middle of the
gap. Wider gaps enclosed more than `max_loop_area` and kept both fibers. On these
scans the guard never stopped a fill.

### 3.5 The border margins of the two prunings

The branch pruning (§3.3 of the algorithm page) skips endpoints within
`branch_length` (12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.branch_length--> px) of the border, the spur pruning (§3.5 there) spares
branches within 2<!--c:afm_nanofiber_analyzer/skeletonizer.py::prune_short_spurs(border_margin)--> px. Each test input was skeletonized with one margin at a time
set to the other's value (experiment border_margins):

| Input | Branch pruning at 2<!--c:afm_nanofiber_analyzer/skeletonizer.py::prune_short_spurs(border_margin)--> px: pixels changed | farthest from the border (px) | Spur pruning at 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.branch_length--> px: pixels changed | farthest from the border (px) |
|---|---|---|---|---|
| tunicate CNF | 0<!--m:border_margins.tunicate.branch_margin_2.changed_px--> | 0<!--m:border_margins.tunicate.branch_margin_2.farthest_from_border_px--> | 8<!--m:border_margins.tunicate.spur_margin_wide.changed_px--> | 12<!--m:border_margins.tunicate.spur_margin_wide.farthest_from_border_px--> |
| higher-plant TOC | 0<!--m:border_margins.hplantTOC.branch_margin_2.changed_px--> | 0<!--m:border_margins.hplantTOC.branch_margin_2.farthest_from_border_px--> | 0<!--m:border_margins.hplantTOC.spur_margin_wide.changed_px--> | 0<!--m:border_margins.hplantTOC.spur_margin_wide.farthest_from_border_px--> |
| Bruker NDTOC | 8<!--m:border_margins.NDTOC.branch_margin_2.changed_px--> | 7<!--m:border_margins.NDTOC.branch_margin_2.farthest_from_border_px--> | 21<!--m:border_margins.NDTOC.spur_margin_wide.changed_px--> | 13<!--m:border_margins.NDTOC.spur_margin_wide.farthest_from_border_px--> |
Rendered, the narrower branch-pruning margin removed short branches running into the
border, and the wider spur-pruning margin kept short spurs next to the border
that the code removes. Either way the change stays within a band along the
border; no reason for the two margins to differ was found.

### 3.6 The diagonal Y kernel of the branch-point search

`imp_tools.branchedPoints` matches the skeleton against hit-or-miss kernels. One
of them, the diagonal Y kernel, leaves 4<!--n:definition--> of its 9<!--n:definition--> cells free so that it catches Y
junctions at angles the axis-aligned kernels miss. On the default skeleton of
each test input (experiment diagonal_ybranch) it was the only kernel to find
52<!--m:diagonal_ybranch.all.only_diagonal_y--> of the 113<!--m:diagonal_ybranch.all.branch_points--> branch points: 15<!--m:diagonal_ybranch.tunicate.only_diagonal_y--> of 33<!--m:diagonal_ybranch.tunicate.branch_points--> on the tunicate scan, 3<!--m:diagonal_ybranch.hplantTOC.only_diagonal_y--> of 5<!--m:diagonal_ybranch.hplantTOC.branch_points--> on the
higher-plant TOC scan and 34<!--m:diagonal_ybranch.NDTOC.only_diagonal_y--> of 75<!--m:diagonal_ybranch.NDTOC.branch_points--> on the Bruker scan. Each pixel only this kernel finds has at least three
8<!--n:definition-->-connected skeleton neighbours (pixels with fewer: 0<!--m:diagonal_ybranch.all.only_diagonal_y_below_3_neighbours-->), so none of them lies on a
plain stretch of the skeleton, where a pixel has two.

### 3.7 Rings removed with their fiber sections

`Skeletonizer.remove_small_and_ring` removes every skeleton component without an
endpoint (§3.7 of the algorithm page). On the three test inputs analyzed at the
defaults (experiment ring_components), 2<!--m:ring_components.all.rings--> such components reached it, and each
was rendered over the calibrated height image with the skeleton entering the
step. On the tunicate scan, 1<!--m:ring_components.tunicate.rings--> ring of 77<!--m:ring_components.tunicate.ring_pixels--> px runs along the sections of the
fibers that bound one cell of the mesh; those sections are absent from the stored
skeleton, so no fiber is measured along them. On the higher-plant TOC scan,
1<!--m:ring_components.hplantTOC.rings--> ring of 41<!--m:ring_components.hplantTOC.ring_pixels--> px outlines a short, bright, wide object, and whether that object
is a fiber could not be told. The Bruker scan has 0<!--m:ring_components.NDTOC.rings--> rings.

## 4. Centerline and kinks

See [Analysis algorithms](algorithms.md) §4.

### 4.1 A straight fiber below a Y junction

Below a Y junction on the bundled higher-plant TOC scan, the earlier polyline
rule reads the skeleton as a 118<!--m:y_branch_kink.old_rule_angle_deg-->° "kink" on a fiber that does not bend
there; the current rule, on the centerline, reports 0<!--m:y_branch_kink.current_kinks_within_one_width--> kinks within one width
of it (experiment y_branch_kink).

### 4.2 Why the half-maximum midpoint at a quarter width

The default centerline, `"half_max_025w"`, was chosen from the comparisons of
this section and the next.

**Why the half-maximum midpoint.** The obvious alternative is the crest of each
cross-section, but a fibril with an anisotropic cross-section turns its tallest
edge to alternating sides as it twists; twisted cellulose nanofibrils have been
imaged by AFM, and in AFM amplitude images the twist is observable only where
the cross-section has distinct corners (Usov et al., 2015<!--n:citation-->, *Nat. Commun.* 6<!--n:citation-->, 7564<!--n:citation-->). On the 5<!--m:synthetic_centerline.ribbons.anisotropic_count--> twisted ribbons of the
synthetic suite (rectangular sections of 4<!--n:value tried-->×2<!--n:value tried--> to 16<!--n:value tried-->×3<!--n:value tried--> nm on a straight
axis, drawn with a 10<!--c:scripts/synthetic_suite.py::RIBBON_TIP_NM--> nm probe), the crest strayed farthest from the axis of
the three lines measured (the default line, the quarter-height midpoint and the
crest) on 4<!--m:synthetic_centerline.ribbons.crest_farthest_of_three--> of them. Its root-mean-square lateral offset was 0.99<!--m:synthetic_centerline.ribbons.crest_over_default_range[0]-->–1.48<!--m:synthetic_centerline.ribbons.crest_over_default_range[1]--> times
that of the default line; the exception, at 0.99<!--m:synthetic_centerline.ribbons.crest_over_default_range[0]-->, was the 10<!--n:value tried-->×3<!--n:value tried--> nm ribbon twisting
every 150<!--n:value tried--> nm, the shortest twist period of the suite. The kink rule reported 0<!--m:synthetic_centerline.ribbons.kinks_reported--> kinks on
the 6<!--m:synthetic_centerline.ribbons.count--> ribbon scans, which include a round control fiber (experiment
synthetic_centerline). A lower level was not uniformly better: the
quarter-height midpoint sat closer to the axis than the default line on 4<!--m:synthetic_centerline.ribbons.quarter_closer_than_default--> of
the 5<!--m:synthetic_centerline.ribbons.anisotropic_count--> ribbons, but background bumps pulled it up to 3.6<!--m:synthetic_centerline.G_circle_d3.max_nm.quarter_max--> nm off the thin, round
control fiber.

**The probe apex.** How the swing depends on the probe was checked as follows.
Three of the ribbons (16<!--n:value tried-->×3<!--n:value tried-->, 10<!--n:value tried-->×3<!--n:value tried--> and 6<!--n:value tried-->×2<!--n:value tried--> nm, twist period
300<!--n:value tried--> nm) were drawn without noise, tilt or roughness and dilated by a spherical
apex of radius 0<!--n:value tried--> (no dilation), 10<!--n:value tried--> and 40<!--n:value tried--> nm, and each line was placed on the
pixel track of the true axis (experiment ribbon_tip_swing). The table gives the
root-mean-square lateral offset from the axis (nm) over the middle of the track.

| Ribbon (nm) | Apex radius (nm) | default line | quarter-height midpoint | centroid | crest |
|---|---|---|---|---|---|
| 16<!--n:value tried-->×3<!--n:value tried--> | 0<!--n:value tried--> | 1.48<!--m:ribbon_tip_swing.16x3.R0.half_max_025w.rms_nm--> | 0.69<!--m:ribbon_tip_swing.16x3.R0.quarter_max.rms_nm--> | 1.11<!--m:ribbon_tip_swing.16x3.R0.centroid.rms_nm--> | 2.99<!--m:ribbon_tip_swing.16x3.R0.crest.rms_nm--> |
| 16<!--n:value tried-->×3<!--n:value tried--> | 10<!--n:value tried--> | 3.41<!--m:ribbon_tip_swing.16x3.R10.half_max_025w.rms_nm--> | 2.37<!--m:ribbon_tip_swing.16x3.R10.quarter_max.rms_nm--> | 2.89<!--m:ribbon_tip_swing.16x3.R10.centroid.rms_nm--> | 4.48<!--m:ribbon_tip_swing.16x3.R10.crest.rms_nm--> |
| 16<!--n:value tried-->×3<!--n:value tried--> | 40<!--n:value tried--> | 3.31<!--m:ribbon_tip_swing.16x3.R40.half_max_025w.rms_nm--> | 3.24<!--m:ribbon_tip_swing.16x3.R40.quarter_max.rms_nm--> | 3.23<!--m:ribbon_tip_swing.16x3.R40.centroid.rms_nm--> | 3.24<!--m:ribbon_tip_swing.16x3.R40.crest.rms_nm--> |
| 10<!--n:value tried-->×3<!--n:value tried--> | 0<!--n:value tried--> | 0.74<!--m:ribbon_tip_swing.10x3.R0.half_max_025w.rms_nm--> | 0.45<!--m:ribbon_tip_swing.10x3.R0.quarter_max.rms_nm--> | 0.66<!--m:ribbon_tip_swing.10x3.R0.centroid.rms_nm--> | 1.82<!--m:ribbon_tip_swing.10x3.R0.crest.rms_nm--> |
| 10<!--n:value tried-->×3<!--n:value tried--> | 10<!--n:value tried--> | 1.97<!--m:ribbon_tip_swing.10x3.R10.half_max_025w.rms_nm--> | 1.54<!--m:ribbon_tip_swing.10x3.R10.quarter_max.rms_nm--> | 1.75<!--m:ribbon_tip_swing.10x3.R10.centroid.rms_nm--> | 2.68<!--m:ribbon_tip_swing.10x3.R10.crest.rms_nm--> |
| 10<!--n:value tried-->×3<!--n:value tried--> | 40<!--n:value tried--> | 2.05<!--m:ribbon_tip_swing.10x3.R40.half_max_025w.rms_nm--> | 1.96<!--m:ribbon_tip_swing.10x3.R40.quarter_max.rms_nm--> | 1.99<!--m:ribbon_tip_swing.10x3.R40.centroid.rms_nm--> | 2.08<!--m:ribbon_tip_swing.10x3.R40.crest.rms_nm--> |
| 6<!--n:value tried-->×2<!--n:value tried--> | 0<!--n:value tried--> | 0.48<!--m:ribbon_tip_swing.6x2.R0.half_max_025w.rms_nm--> | 0.37<!--m:ribbon_tip_swing.6x2.R0.quarter_max.rms_nm--> | 0.43<!--m:ribbon_tip_swing.6x2.R0.centroid.rms_nm--> | 0.83<!--m:ribbon_tip_swing.6x2.R0.crest.rms_nm--> |
| 6<!--n:value tried-->×2<!--n:value tried--> | 10<!--n:value tried--> | 1.25<!--m:ribbon_tip_swing.6x2.R10.half_max_025w.rms_nm--> | 1.06<!--m:ribbon_tip_swing.6x2.R10.quarter_max.rms_nm--> | 1.16<!--m:ribbon_tip_swing.6x2.R10.centroid.rms_nm--> | 1.64<!--m:ribbon_tip_swing.6x2.R10.crest.rms_nm--> |
| 6<!--n:value tried-->×2<!--n:value tried--> | 40<!--n:value tried--> | 1.32<!--m:ribbon_tip_swing.6x2.R40.half_max_025w.rms_nm--> | 1.27<!--m:ribbon_tip_swing.6x2.R40.quarter_max.rms_nm--> | 1.29<!--m:ribbon_tip_swing.6x2.R40.centroid.rms_nm--> | 1.37<!--m:ribbon_tip_swing.6x2.R40.crest.rms_nm--> |

Relative to the crest, the default line strayed 0.41<!--m:ribbon_tip_swing.R0.default_over_crest_range[0]-->–0.58<!--m:ribbon_tip_swing.R0.default_over_crest_range[1]--> times as far without
dilation, 0.74<!--m:ribbon_tip_swing.R10.default_over_crest_range[0]-->–0.76<!--m:ribbon_tip_swing.R10.default_over_crest_range[1]--> times at a 10<!--n:value tried--> nm apex and 0.97<!--m:ribbon_tip_swing.R40.default_over_crest_range[0]-->–1.02<!--m:ribbon_tip_swing.R40.default_over_crest_range[1]--> times at 40<!--n:value tried--> nm; at
40<!--n:value tried--> nm the default line, the quarter-height midpoint and the centroid all strayed
0.93<!--m:ribbon_tip_swing.R40.height_lines_over_crest_range[0]-->–1.02<!--m:ribbon_tip_swing.R40.height_lines_over_crest_range[1]--> times as far as the crest. On these three ribbons and three apex radii, the
blunter the apex, the closer the swing of each of these three lines came to
that of the crest.

**Why a quarter width.** The smoothing width sets how close two features may
lie before the centerline averages them into one. The test used the same-sense
corner pairs of the synthetic suite: 8<!--m:synthetic_centerline.pairs--> scans, each holding two
60<!--n:value tried-->° corners 1–3<!--n:value tried--> $W$ apart:

| Smoothing of the frame and offsets | Corner pairs judged as one bend | Median distance, corner vertex to centerline (range over the spacings) | Median distance to the true centerline |
|---|---|---|---|
| $W/2$ | 2<!--m:synthetic_centerline.pairs_w2.merged_pairs--> of 8<!--m:synthetic_centerline.pairs--> | 0.94<!--m:synthetic_centerline.pairs_w2.vertex_median_px_range[0]-->–1.13<!--m:synthetic_centerline.pairs_w2.vertex_median_px_range[1]--> px | 0.11<!--m:synthetic_centerline.pairs_w2.centerline_median_px--> px |
| $W/4$ (default) | 1<!--m:synthetic_centerline.pairs_w4.merged_pairs--> of 8<!--m:synthetic_centerline.pairs--> | 0.59<!--m:synthetic_centerline.pairs_w4.vertex_median_px_range[0]-->–0.89<!--m:synthetic_centerline.pairs_w4.vertex_median_px_range[1]--> px | 0.11<!--m:synthetic_centerline.pairs_w4.centerline_median_px--> px |

**Accuracy against known centerlines.** On the 60<!--m:synthetic_centerline.scans_af--> scans of groups A–F of the
synthetic suite, rendered with a spherical probe (corners, zigzags, corner
pairs, corners near an end, straight fibers, arcs, meanders, crossings and
junctions):

| | Median distance to the true centerline | 95<!--n:definition-->th percentile | Contour length error (range over groups of scans) |
|---|---|---|---|
| Half-maximum centerline | 0.11<!--m:synthetic_centerline.half_max_025w.median_px--> px | 0.37<!--m:synthetic_centerline.half_max_025w.p95_px--> px | −0.5<!--m:synthetic_centerline.half_max_025w.length_error_percent_range[0]--> to +2.3<!--m:synthetic_centerline.half_max_025w.length_error_percent_range[1]--> % |
| Skeleton track (corrected chain-code length) | 0.29<!--m:synthetic_centerline.skeleton_track.median_px--> px | 0.90<!--m:synthetic_centerline.skeleton_track.p95_px--> px | −0.5<!--m:synthetic_centerline.skeleton_track.length_error_percent_range[0]--> to +3.8<!--m:synthetic_centerline.skeleton_track.length_error_percent_range[1]--> % |

The contour length error is measured between the points of the true centerline
nearest the two ends of the measured line, so it leaves out the length the
ends add or lose; that is measured in §4.14.

These are the scenes the centerline and the kink rule were chosen on
(`scripts/synthetic_suite.py`), so, like the visual reference of §4.4, they
served as a development set rather than an independent test.

### 4.3 The selectable centerlines compared

Two caveats apply to the table:

- **Median distance** is, for each of the groups A–F of the synthetic suite, the
  median distance to the true centerline in nm; the column gives the range
  over the groups (experiment synthetic_centerline).
- **Real scans** scores a centerline against the visual reference with the
  excess-turning rule, as clear kinks found / missed / reported bends that
  match no marked kink. Detections displaced 1–2<!--n:definition--> widths from a mark (the
  "Found 1–2<!--n:definition--> widths from the mark" column of §4.4) and "merged" marks, where one
  detection spans two marks, are left out, so found and missed need not add up
  to 53<!--m:kink_reference.clear_marks-->. Only three centerlines were scored.

| `centerline_method` | Median distance (nm) | Real scans | Notes |
|---|---|---|---|
| `"half_max_025w"` (default) | 0.22<!--m:synthetic_centerline.half_max_025w.group_median_nm_range[0]-->–0.24<!--m:synthetic_centerline.half_max_025w.group_median_nm_range[1]--> | 49<!--m:kink_reference.default.found--> / 3<!--m:kink_reference.default.missed--> / 63<!--m:kink_reference.default.false--> | |
| `"half_max_05w"` | 0.19<!--m:synthetic_centerline.half_max_05w.group_median_nm_range[0]-->–0.26<!--m:synthetic_centerline.half_max_05w.group_median_nm_range[1]--> | 48<!--m:kink_reference.hm05.found--> / 4<!--m:kink_reference.hm05.missed--> / 45<!--m:kink_reference.hm05.false--> | The fewest unmatched bends of the three scored, but it merged the two corners of 2<!--m:synthetic_centerline.pairs_w2.merged_pairs--> of the 8<!--m:synthetic_centerline.pairs--> synthetic same-sense pairs (the default: 1<!--m:synthetic_centerline.pairs_w4.merged_pairs-->), and slightly stronger smoothing raised the misses to 10–12<!--m:kink_reference.hm05_stronger.missed_range-->. |
| `"skeleton_pixels"` | 0.54<!--m:synthetic_centerline.skeleton_pixels.group_median_nm_range[0]-->–0.64<!--m:synthetic_centerline.skeleton_pixels.group_median_nm_range[1]--> | 51<!--m:kink_reference.skeleton_pixels.found--> / 1<!--m:kink_reference.skeleton_pixels.missed--> / 133<!--m:kink_reference.skeleton_pixels.false--> | The staircase and the swing at junctions read as bends. |
| `"smoothed_skeleton_05w"`, `"smoothed_skeleton_1w"` | 0.37<!--m:synthetic_centerline.smoothed_skeleton_05w.group_median_nm_range[0]-->–0.51<!--m:synthetic_centerline.smoothed_skeleton_05w.group_median_nm_range[1]--> / 0.44<!--m:synthetic_centerline.smoothed_skeleton_1w.group_median_nm_range[0]-->–0.95<!--m:synthetic_centerline.smoothed_skeleton_1w.group_median_nm_range[1]--> | not scored | |
| `"quarter_max"` | 0.20<!--m:synthetic_centerline.quarter_max.group_median_nm_range[0]-->–0.25<!--m:synthetic_centerline.quarter_max.group_median_nm_range[1]--> | not scored | Closer to the axis than the default on 4<!--m:synthetic_centerline.ribbons.quarter_closer_than_default--> of the 5<!--m:synthetic_centerline.ribbons.anisotropic_count--> twisted ribbons, but pulled up to 3.6<!--m:synthetic_centerline.G_circle_d3.max_nm.quarter_max--> nm off the thin, round control fiber. |
| `"centroid"` | 0.31<!--m:synthetic_centerline.centroid.group_median_nm_range[0]-->–0.39<!--m:synthetic_centerline.centroid.group_median_nm_range[1]--> | not scored | |
| `"crest"` | 0.43<!--m:synthetic_centerline.crest.group_median_nm_range[0]-->–0.48<!--m:synthetic_centerline.crest.group_median_nm_range[1]--> | not scored | The farthest from the axis on 4<!--m:synthetic_centerline.ribbons.crest_farthest_of_three--> of the 5<!--m:synthetic_centerline.ribbons.anisotropic_count--> twisted ribbons (0.99<!--m:synthetic_centerline.ribbons.crest_over_default_range[0]-->–1.48<!--m:synthetic_centerline.ribbons.crest_over_default_range[1]--> times as far as the default). |

### 4.4 The kink rule against the visual reference

"Unmatched" counts reported bends that match no marked kink; these are the
false detections referred to below.

| Rule | Found | Found 1–2<!--n:definition--> widths from the mark | Missed | Unmatched |
|---|---|---|---|---|
| Excess-turning rule, on the centerline | 49<!--m:kink_reference.default.found--> | 1<!--m:kink_reference.default.displaced--> | 3<!--m:kink_reference.default.missed--> | 63<!--m:kink_reference.default.false--> |
| Earlier polyline rule, on the skeleton track | 42<!--m:kink_reference.old_rule.found--> | 3<!--m:kink_reference.old_rule.displaced--> | 8<!--m:kink_reference.old_rule.missed--> | 76<!--m:kink_reference.old_rule.false--> |

The earlier rule's row applies `KinkDetector.kinks_and_decomposed_from_track`,
kept for bundles of format 1.0<!--n:bundle format version--> (`kink_decompose_px` = 3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kink_decompose_px--> px, `kinkangle_deg` =
150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->°), to the traced skeleton tracks of the same images.

A reported bend within $W$ of a mark the reference calls ambiguous or a
junction is counted neither as found nor as unmatched. Of the 139<!--m:kink_reference.default.detections--> bends the
excess-turning rule reported, 26<!--m:kink_reference.default.exempt--> were such. Per scan, the rule's row reads:

| Scan | Clear kinks marked | Reported bends | Found | Missed | Unmatched | Near an ambiguous or junction mark |
|---|---|---|---|---|---|---|
| higher-plant TOC | 3<!--m:kink_reference.default.hplantTOC.ref--> | 7<!--m:kink_reference.default.hplantTOC.detections--> | 3<!--m:kink_reference.default.hplantTOC.found--> | 0<!--m:kink_reference.default.hplantTOC.missed--> | 3<!--m:kink_reference.default.hplantTOC.false--> | 1<!--m:kink_reference.default.hplantTOC.exempt--> |
| tunicate CNF | 44<!--m:kink_reference.default.tunicate.ref--> | 69<!--m:kink_reference.default.tunicate.detections--> | 42<!--m:kink_reference.default.tunicate.found--> | 2<!--m:kink_reference.default.tunicate.missed--> | 15<!--m:kink_reference.default.tunicate.false--> | 12<!--m:kink_reference.default.tunicate.exempt--> |
| Bruker NDTOC | 6<!--m:kink_reference.default.NDTOC.ref--> | 63<!--m:kink_reference.default.NDTOC.detections--> | 4<!--m:kink_reference.default.NDTOC.found--> | 1<!--m:kink_reference.default.NDTOC.missed--> | 45<!--m:kink_reference.default.NDTOC.false--> | 13<!--m:kink_reference.default.NDTOC.exempt--> |

The higher-plant TOC and Bruker NDTOC scans image the same dispersion; on them
the rule reported 7<!--m:kink_reference.default.hplantTOC.detections--> and 63<!--m:kink_reference.default.NDTOC.detections--> bends where the reference marks 3<!--m:kink_reference.default.hplantTOC.ref--> and 6<!--m:kink_reference.default.NDTOC.ref--> clear kinks.

The lengths of the rule are multiples of $W$ set from $W$ being the resolution
of the image and were not optimized against this reference, but the rule and
its centerline were chosen among candidates by their scores on it, so the
reference served as a development set rather than an independent test; no
held-out scans were scored. Against the marks two people made (§4.19), the
earlier polyline rule does not find fewer clear kinks than the excess-turning
rule, and at other pixel sizes its fixed `kink_decompose_px` loses kinks or
adds unmatched bends (§4.21).
Changing any one of them to a neighbouring value moved the clear kinks found
within 48–51<!--m:kink_reference.sens_all.found_range--> and the unmatched bends within 46–82<!--m:kink_reference.sens_all.false_range--> (49<!--m:kink_reference.default.found--> and 63<!--m:kink_reference.default.false--> at
the defaults). The only drop in the clear kinks found came from stronger
smoothing of the heading: 48<!--m:kink_reference.sens_heading_0.35.found--> with the heading smoothed over 0.35<!--n:value tried--> W.

| Length | Default | Neighbouring values tried |
|---|---|---|
| centerline smoothing | W/4 | ×0.6<!--n:value tried-->, ×1.4<!--n:value tried--> |
| window half-length $c$ | 0.75<!--c:afm_nanofiber_analyzer/kink_detector.py::_CORE_WIDTHS--> W | 0.6<!--n:value tried--> W, 0.9<!--n:value tried--> W |
| flank length $f$ | 1.0<!--c:afm_nanofiber_analyzer/kink_detector.py::_FLANK_WIDTHS--> W | 0.75<!--n:value tried--> W, 1.5<!--n:value tried--> W |
| heading smoothing $\sigma$ | 0.25<!--c:afm_nanofiber_analyzer/kink_detector.py::_HEADING_SIGMA_WIDTHS--> W | 0.15<!--n:value tried--> W, 0.35<!--n:value tried--> W |
| end margin | 1.5<!--c:afm_nanofiber_analyzer/kink_detector.py::END_MARGIN_WIDTHS--> W | 1.0<!--n:value tried--> W, 2.0<!--n:value tried--> W |
| suppression radius | 0.75<!--c:afm_nanofiber_analyzer/kink_detector.py::_SUPPRESS_WIDTHS--> W | 0.5<!--n:value tried--> W, 1.0<!--n:value tried--> W |

Without the candidates taken from the maxima of the window turning itself, the
rule found 47<!--m:turn_maxima.without.found--> instead of 49<!--m:turn_maxima.with.found--> of the clear reference kinks, and reported
49<!--m:turn_maxima.without.false--> instead of 63<!--m:turn_maxima.with.false--> unmatched bends (experiment turn_maxima).

§4.19 scores the same rule against the kinks two people marked.

### 4.5 The angle stored for a kink

The excess turning read low on sharp synthetic corners, where the probe and the
centerline round the apex:

| Corner turning | Excess turning read |
|---|---|
| 40<!--n:value tried-->° | 38–39<!--m:synthetic_kinks.corner40.excess_read_range_deg-->° |
| 60<!--n:value tried-->° | 56–59<!--m:synthetic_kinks.corner60.excess_read_range_deg-->° |
| 90<!--n:value tried-->° | 85–87<!--m:synthetic_kinks.corner90.excess_read_range_deg-->° |
| 120<!--n:value tried-->° | 100–102<!--m:synthetic_kinks.corner120.excess_read_range_deg-->° |

A bend just above the threshold can therefore read below it: the bend drawn at
33.5<!--m:test_suite_bend.drawn_turn_deg-->° in the test suite reads 27.3<!--m:test_suite_bend.read_excess_deg-->° (experiment test_suite_bend). This is why the
angle stored for a kink is read from its arms rather than taken as 180<!--n:definition-->° minus
the excess. On synthetic corners of 120<!--n:example-->°, 140<!--n:example-->° and 145<!--n:example-->° interior angle rendered
with a 10<!--c:scripts/kink_rule_sweep.py::TIP_RADIUS_NM--> nm probe, the median angle error over the corners found, pooled over
the 3<!--c:scripts/kink_rule_sweep.py::len(NOISES_NM)--> noise levels, was:

| Apparent width | Arm angle | 180<!--n:definition-->° minus the excess |
|---|---|---|
| 3.5<!--m:kink_rule_sweep.W5.measured_width_px--> px | 0.7<!--m:kink_rule_sweep.W5.arm_error_deg-->° | 1.6<!--m:kink_rule_sweep.W5.excess_error_deg-->° |
| 5.75<!--m:kink_rule_sweep.W8.measured_width_px--> px | 1.9<!--m:kink_rule_sweep.W8.arm_error_deg-->° | 2.4<!--m:kink_rule_sweep.W8.excess_error_deg-->° |
| 11.5<!--m:kink_rule_sweep.W16.measured_width_px--> px | 2.65<!--m:kink_rule_sweep.W16.arm_error_deg-->° | 4.5<!--m:kink_rule_sweep.W16.excess_error_deg-->° |

At every width the arm angle was the closer of the two.

The arms also carry the fiber's own turning between their centres, which lie
$2\,W$ apart when neither arm is cut short, and nothing is subtracted for it. A corner
of 40<!--n:value tried-->°, 60<!--n:value tried-->° or 90<!--n:value tried-->° turning was placed on a fiber that curves at radius $R$ on both
sides of it (60<!--c:scripts/measure_docs.py::ARC_KINK_ARC_TURN_DEG-->° of arc on each side, then straight), the same way as the corner or
the opposite way, and on a straight fiber, with the fiber and background of the
sweep above at a designed width of 8<!--n:value tried--> px (measured $W$ = 5.75<!--m:kink_angle_on_arcs.measured_width_px--> px), 4<!--c:scripts/measure_docs.py::len(ARC_KINK_SEEDS)--> seeds each
(experiment kink_angle_on_arcs). The median of the stored angle minus the
interior angle between the tangents at the corner, with the corners found out
of those placed:

| $R$ (px) | $2W/R$ | Fiber curving the same way | Fiber curving the opposite way |
|---|---|---|---|
| — | — | +1.2<!--m:kink_angle_on_arcs.straight.median_error_deg-->° (12<!--m:kink_angle_on_arcs.straight.found-->/12<!--m:kink_angle_on_arcs.straight.cases-->) | — |
| 80<!--x:10 * 8--> | 8.2<!--m:kink_angle_on_arcs.r10.predicted_deg-->° | −8.1<!--m:kink_angle_on_arcs.r10.same.median_error_deg-->° (8<!--m:kink_angle_on_arcs.r10.same.found-->/12<!--m:kink_angle_on_arcs.r10.same.cases-->) | +9.1<!--m:kink_angle_on_arcs.r10.opposite.median_error_deg-->° (12<!--m:kink_angle_on_arcs.r10.opposite.found-->/12<!--m:kink_angle_on_arcs.r10.opposite.cases-->) |
| 40<!--x:5 * 8--> | 16.5<!--m:kink_angle_on_arcs.r5.predicted_deg-->° | −16.7<!--m:kink_angle_on_arcs.r5.same.median_error_deg-->° (12<!--m:kink_angle_on_arcs.r5.same.found-->/12<!--m:kink_angle_on_arcs.r5.same.cases-->) | +19.0<!--m:kink_angle_on_arcs.r5.opposite.median_error_deg-->° (8<!--m:kink_angle_on_arcs.r5.opposite.found-->/12<!--m:kink_angle_on_arcs.r5.opposite.cases-->) |
| 24<!--x:3 * 8--> | 27.5<!--m:kink_angle_on_arcs.r3.predicted_deg-->° | −27.5<!--m:kink_angle_on_arcs.r3.same.median_error_deg-->° (12<!--m:kink_angle_on_arcs.r3.same.found-->/12<!--m:kink_angle_on_arcs.r3.same.cases-->) | +30.4<!--m:kink_angle_on_arcs.r3.opposite.median_error_deg-->° (8<!--m:kink_angle_on_arcs.r3.opposite.found-->/12<!--m:kink_angle_on_arcs.r3.opposite.cases-->) |

A fiber curving the same way as the corner made the stored angle sharper, one
curving the opposite way blunter, by about $2W/R$.

On the three bundled scans that turning was read for every kink on the flanks
the kink rule reads, and counted when both flanks curve the same way: over
139<!--m:kink_angle_on_arcs.bundled.kinks--> kinks its median was 0<!--m:kink_angle_on_arcs.bundled.median_abs_deg-->°, it exceeded 10<!--n:value tried-->° at 22<!--m:kink_angle_on_arcs.bundled.over_10_deg--> and reached 85<!--m:kink_angle_on_arcs.bundled.max_abs_deg-->°. Rendered over
the calibrated height image, none of the 12<!--n:number rendered--> kinks with the largest turning was a
corner on a smoothly curving fiber: they lay at crossings or junctions, on
faint strands and tangles, where a fiber ran into background texture, beside a
particle, where low strands meet a bright fiber from the side, on a thin
fiber with a step beside a crossing, and at the tip of a hairpin turn.

### 4.6 Synthetic shapes

- On synthetic zigzags, corners 1.5–3<!--n:value tried--> $W$ apart were all found
  (30<!--m:synthetic_kinks.zigzag_1.5W_up.found--> of 30<!--m:synthetic_kinks.zigzag_1.5W_up.clear-->), but corners 1<!--n:value tried--> $W$ apart only 4<!--m:synthetic_kinks.zigzag1W.found--> of 10<!--m:synthetic_kinks.zigzag1W.clear-->.
- No bend was reported on straight fibers (0<!--m:synthetic_kinks.straight.reported--> on 2<!--m:synthetic_kinks.straight.scans--> scans), arcs of radius
  3–10<!--n:value tried--> $W$ (0<!--m:synthetic_kinks.arcs.reported--> on 6<!--m:synthetic_kinks.arcs.scans-->), crossings and junctions (0<!--m:synthetic_kinks.crossings_branches.reported--> on 10<!--m:synthetic_kinks.crossings_branches.scans-->) or twisted
  ribbons (0<!--m:synthetic_centerline.ribbons.kinks_reported--> on 6<!--m:synthetic_centerline.ribbons.count-->).
- Every isolated corner of 40<!--n:value tried-->° or more was found (8<!--m:synthetic_kinks.corners_40_up.found--> of 8<!--m:synthetic_kinks.corners_40_up.clear-->).
- 11<!--m:synthetic_kinks.sines.reported--> bends were reported on 4<!--m:synthetic_kinks.sines.scans--> sine meanders whose tightest radius is
  1.6–1.8<!--m:synthetic_kinks.sines.tightest_radius_w_range--> $W$. Below a radius of about $2.9\,W$ the window alone turns more than
  30<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg|180 - v-->°, and where the curvature changes quickly the flanks do not account for it.
- The earlier polyline rule reported 31<!--m:synthetic_kinks.old_rule.arcs_sines_reported--> bends on the same arcs and meanders
  (experiment synthetic_kinks).

### 4.7 The per-centerline noise floor

The noise floor ships off because it did not separate the false detections from
the real kinks. Scored against the visual reference
(`scripts/kink_reference_score.py`):

| Noise-floor factor | Clear kinks lost | False detections removed |
|---|---|---|
| 3<!--n:value tried--> | 3<!--m:kink_reference.noise3.lost--> | 8<!--m:kink_reference.noise3.fewer_false--> |
| 4<!--n:value tried--> | 5<!--m:kink_reference.noise4.lost--> | 10<!--m:kink_reference.noise4.fewer_false--> |

The false detections on these scans are rounded bends, tangles, bends next to
crossings, bends on faint strands, and shallow bends whose excess turning only just clears
the threshold, not noise: 23<!--m:kink_reference.default.false_excess_30_40--> of the 63<!--m:kink_reference.default.false--> have an excess of 30<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg|180 - v-->–40<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg|190 - v-->°. For
13<!--m:kink_reference.default.false_arm_turn_below_threshold--> of them the turning read from the arms (180<!--n:definition-->° − `ka`) falls below
30<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg|180 - v-->°, because the arm angle is measured apart from the excess turning the rule
tests. A heavily bent fiber's own kinks raise its floor, which is where the
lost clear kinks lay. On the synthetic sweep the floor changed the false bends
on the straight, arc and sine fibers only at the finest pixel size with the
heaviest noise (11.5<!--m:kink_rule_sweep.W16.measured_width_px--> px width, 0.30<!--n:value tried--> nm pixel noise), from 5.4<!--m:kink_rule_sweep.W16.n0.30.base.fp_per_um--> to 4.1<!--m:kink_rule_sweep.W16.n0.30.k3.fp_per_um--> per µm. At
that setting the bends reported on the 165<!--n:example-->° bend, which must not be
reported, went from 6<!--m:kink_rule_sweep.W16.n0.30.base.kink165_reported--> without it to 3<!--m:kink_rule_sweep.W16.n0.30.k3.kink165_reported--> with it. It changed none of the corners found;
at the coarsest pixel size with the heaviest noise, for example, 4<!--m:kink_rule_sweep.W3.n0.30.base.kinked_found--> were found
without it and 4<!--m:kink_rule_sweep.W3.n0.30.k3.kinked_found--> with it (§4.8).

### 4.8 Where the rule applied in the sweep

The apparent width here is the $W$ the pipeline measured on the straight fiber
of each setting, not the width the synthetic scan was designed with. Each
corner was drawn at 3<!--c:scripts/kink_rule_sweep.py::len(NOISES_NM)--> noise levels with 2<!--c:scripts/kink_rule_sweep.py::len(SEEDS)--> seeds, 6<!--m:kink_rule_sweep.W5.kink120.cases--> scans per angle and
width.

- At 3.5<!--m:kink_rule_sweep.W5.measured_width_px--> px every corner was found (6<!--m:kink_rule_sweep.W5.kink120.found-->, 6<!--m:kink_rule_sweep.W5.kink140.found--> and 6<!--m:kink_rule_sweep.W5.kink145.found--> of 6<!--m:kink_rule_sweep.W5.kink145.cases-->).
- At 5.75<!--m:kink_rule_sweep.W8.measured_width_px--> px every corner was found (6<!--m:kink_rule_sweep.W8.kink120.found-->, 6<!--m:kink_rule_sweep.W8.kink140.found--> and 6<!--m:kink_rule_sweep.W8.kink145.found--> of 6<!--m:kink_rule_sweep.W8.kink140.cases-->).
- At 11.5<!--m:kink_rule_sweep.W16.measured_width_px--> px each angle was found in 5<!--m:kink_rule_sweep.W16.kink120.found-->, 5<!--m:kink_rule_sweep.W16.kink140.found--> and 5<!--m:kink_rule_sweep.W16.kink145.found--> of 6<!--m:kink_rule_sweep.W16.kink140.cases-->: every time
  at pixel noise up to 0.15<!--n:value tried--> nm, and in 1<!--m:kink_rule_sweep.W16.n0.30.kink120.found--> of 2<!--c:scripts/kink_rule_sweep.py::len(SEEDS)--> scans at 0.30<!--n:value tried--> nm. At that noise,
  rendered, background calibration removed most of the height of the
  near-horizontal arm, which the raw scan shows unbroken. In one of these
  scans the fiber mask covered only part of the arm, and filling the masked
  pixels from the nearest unmasked ones, which lay on the arm itself, put
  nearly all of its height into the background; smoothing along the scan lines,
  which the arm runs along, kept it there, whereas with the scan turned by
  90<!--n:value tried-->° the same smoothing took most of it out of the background.
  `background_warnings` warned on that scan (`flank_step_low` and
  `relief_absorbed`). The tracing split that arm into many fragments, and false
  bends gathered on it. On the
  straight, arc and sine fibers of the same setting the rule reported 5.4<!--m:kink_rule_sweep.W16.n0.30.base.fp_per_um-->
  false bends per µm.
- At the three finer pixel sizes, at pixel noise up to 0.15<!--n:value tried--> nm, the straight
  fibers, arcs and meanders carried no false positive, and there was none on a
  165<!--n:example-->° bend.
- At the coarsest pixel size of the sweep (5.2<!--c:scripts/kink_rule_sweep.py::APPARENT_WIDTH_NM|v / 3--> nm, where the fiber spans
  fewer pixels than at the 3.5<!--m:kink_rule_sweep.W5.measured_width_px--> px setting), the width measured below
  2<!--c:afm_nanofiber_analyzer/centerline.py::_MIN_WIDTH_PX--> px and was raised to 2<!--m:kink_rule_sweep.W3.measured_width_px--> px. The 120<!--n:example-->° corner was found in 6<!--m:kink_rule_sweep.W3.kink120.found--> of
  6<!--m:kink_rule_sweep.W3.kink120.cases--> scans, the 145<!--n:example-->° corner in 5<!--m:kink_rule_sweep.W3.kink145.found--> and the 140<!--n:example-->° corner in 5<!--m:kink_rule_sweep.W3.kink140.found-->. Rendered, the
  six 140<!--n:example-->° scans are traced unbroken through the corner, and the other bends the
  rule reported there lie at the end of the diagonal arm: with the
  width at 2<!--m:kink_rule_sweep.W3.measured_width_px--> px, only bends within 3<!--x:1.5 * 2--> px of a track end are left unjudged. On
  the straight, arc and sine fibers the rule reported between 0.3<!--m:kink_rule_sweep.W3.n0.15.base.fp_per_um--> and
  1.0<!--m:kink_rule_sweep.W3.n0.05.base.fp_per_um--> false bends per µm at every noise level, and 1<!--m:kink_rule_sweep.W3.n0.30.base.kink165_reported--> bend on the 165<!--n:example-->° bend at
  0.30<!--n:value tried--> nm.

### 4.9 The end margin

On the 3<!--n:count--> real bundled scans, 43<!--m:track_ends.hplantTOC.near_branch_percent-->–64<!--m:track_ends.tunicate.near_branch_percent--> % of track ends lie within 3<!--n:definition--> px of a
branch point (experiment track_ends): many track ends are cuts at a crossing,
not fiber ends.

At a margin of $1.0\,W$ the false detections on the bundled scans rose from
63<!--m:kink_reference.default.false--> to 81<!--m:kink_reference.sens_end_1.false--> without a further clear kink being found; at $2.0\,W$ they fell to
46<!--m:kink_reference.sens_end_2.false--> with the same 49<!--m:kink_reference.sens_end_2.found--> clear kinks found. On the synthetic corners 1.5<!--n:value tried--> $W$
from an end, the default judged 2<!--m:synthetic_kinks.margin_default.end1.5W.corners_judged--> of 2<!--m:synthetic_kinks.end_cases_per_distance--> and $2.0\,W$ judged 0<!--m:synthetic_kinks.margin_2W.end1.5W.corners_judged-->; on those 2<!--n:value tried--> $W$ from an
end, the default judged 2<!--m:synthetic_kinks.margin_default.end2W.corners_judged--> of 2<!--m:synthetic_kinks.end_cases_per_distance--> and $2.0\,W$ judged 1<!--m:synthetic_kinks.margin_2W.end2W.corners_judged-->. None of
the 45<!--m:kink_reference.default.unjudged--> bends left unjudged on the bundled scans lay on a clear reference kink.

### 4.10 Crest height against the height at the centerline

On every traceable skeleton component of every test input, with the default
centerline placed as `KinkDetector` places it (experiment crest_height), the
crest height was compared with the calibrated height read at the centerline, at
the reliable points:

| Input | Median difference (nm) | 90<!--n:definition-->th percentile (nm) | Median, % of crest | 90<!--n:definition-->th percentile, % of crest |
|---|---|---|---|---|
| tunicate CNF | 0.071<!--m:crest_height.tunicate.median_nm--> | 0.209<!--m:crest_height.tunicate.p90_nm--> | 0.942<!--m:crest_height.tunicate.median_percent--> | 2.600<!--m:crest_height.tunicate.p90_percent--> |
| higher-plant TOC | 0.014<!--m:crest_height.hplantTOC.median_nm--> | 0.078<!--m:crest_height.hplantTOC.p90_nm--> | 0.809<!--m:crest_height.hplantTOC.median_percent--> | 4.478<!--m:crest_height.hplantTOC.p90_percent--> |
| Bruker NDTOC | 0.023<!--m:crest_height.NDTOC.median_nm--> | 0.125<!--m:crest_height.NDTOC.p90_nm--> | 1.190<!--m:crest_height.NDTOC.median_percent--> | 7.044<!--m:crest_height.NDTOC.p90_percent--> |
The crest height was never below the height at the centerline. Reading the
height at the centerline would therefore make the fiber lower, by the small but
one-sided amounts in the table, because the half-maximum midpoint lies beside the
crest on an asymmetric section.

### 4.11 Height near a cut end

On every test input, along the default centerline of each track at least 5<!--n:definition--> W long
(experiment cut_end_skirt), the crest height near each end was divided by the
track's median crest height and pooled by median, separately for ends cut at a
crossing (within 3<!--n:definition--> px of a branch point) and free ends.

| Input | Cut ends | Ratio at a cut end | Back to 1.05<!--n:definition--> or less within (W) | Ratio at a free end |
|---|---|---|---|---|
| tunicate CNF | 45<!--m:cut_end_skirt.tunicate.cut_ends--> | 1.43<!--m:cut_end_skirt.tunicate.cut.ratio_at_end--> | 0.75<!--m:cut_end_skirt.tunicate.cut.back_within_widths--> | 1.03<!--m:cut_end_skirt.tunicate.free.ratio_at_end--> |
| higher-plant TOC | 7<!--m:cut_end_skirt.hplantTOC.cut_ends--> | 1.26<!--m:cut_end_skirt.hplantTOC.cut.ratio_at_end--> | 1.00<!--m:cut_end_skirt.hplantTOC.cut.back_within_widths--> | 0.99<!--m:cut_end_skirt.hplantTOC.free.ratio_at_end--> |
| Bruker NDTOC | 83<!--m:cut_end_skirt.NDTOC.cut_ends--> | 1.27<!--m:cut_end_skirt.NDTOC.cut.ratio_at_end--> | 0.50<!--m:cut_end_skirt.NDTOC.cut.back_within_widths--> | 0.70<!--m:cut_end_skirt.NDTOC.free.ratio_at_end--> |

Rendered as profiles, the height at a cut end is raised above the fiber's own
height and falls back within about one width, while free ends show no such rise:
the skirt of the other fiber at the crossing reaches past the pixels cleared at
the branch point.

### 4.12 The width limit of a cross-section

`centerline._refine` takes a cross-section as this fiber's only when its full
width at half maximum is at most 1.5<!--c:afm_nanofiber_analyzer/centerline.py::_MAX_SECTION_WIDTHS--> W; the limit is not applied to each half
of it. With each half limited instead to 0.75<!--c:afm_nanofiber_analyzer/centerline.py::_MAX_SECTION_WIDTHS|v / 2--> W from the crest (experiment
section_width_limit), the share of centerline points located on their own
section fell on every test input and rose on none:

| Input | Points | Located, full width (%) | Located, each half (%) |
|---|---|---|---|
| tunicate CNF | 7919<!--m:section_width_limit.tunicate.points--> | 88.1<!--m:section_width_limit.tunicate.reliable_full_percent--> | 83.9<!--m:section_width_limit.tunicate.reliable_half_percent--> |
| higher-plant TOC | 1883<!--m:section_width_limit.hplantTOC.points--> | 92.5<!--m:section_width_limit.hplantTOC.reliable_full_percent--> | 88.2<!--m:section_width_limit.hplantTOC.reliable_half_percent--> |
| Bruker NDTOC | 8788<!--m:section_width_limit.NDTOC.points--> | 81.7<!--m:section_width_limit.NDTOC.reliable_full_percent--> | 75.8<!--m:section_width_limit.NDTOC.reliable_half_percent--> |

The fiber of the tunicate scan that loses the most points, 141<!--m:section_width_limit.tunicate.most_lost.lost--> of its 920<!--m:section_width_limit.tunicate.most_lost.points-->,
was rendered over the calibrated height image with its cross-sections. Most of
the points it loses are the straight stretch from its corner to the right border: a
single fiber, crossed once by another, whose sections are single-peaked with the
crest a little off the middle, so that one half is wider than 0.75<!--c:afm_nanofiber_analyzer/centerline.py::_MAX_SECTION_WIDTHS|v / 2--> W while the
full width stays within 1.5<!--c:afm_nanofiber_analyzer/centerline.py::_MAX_SECTION_WIDTHS--> W.

### 4.13 Curvature of a straight fiber

`measure.fiber_mean_curvature` averages an unsigned curvature, so it reads above
zero on a fiber that is straight. A straight synthetic fiber 2<!--n:condition--> nm high,
with a Gaussian cross-section 20<!--n:condition--> nm wide at half maximum and 1200<!--n:condition--> nm long at
20<!--n:condition-->° to the rows, was imaged at three pixel sizes with three levels of
Gaussian height noise, 5<!--n:condition--> noise draws each, and its mean curvature taken
along the default centerline placed on the pixel track of its axis (experiment
curvature_noise_floor, rad/µm, mean over the draws):

| Pixel (nm) | Noise 0<!--n:condition--> nm | Noise 0.05<!--n:condition--> nm | Noise 0.15<!--n:condition--> nm |
|---|---|---|---|
| 2<!--n:condition--> | 0.02<!--m:curvature_noise_floor.px2.noise0.mean--> | 0.06<!--m:curvature_noise_floor.px2.noise0.05.mean--> | 0.15<!--m:curvature_noise_floor.px2.noise0.15.mean--> |
| 5<!--n:condition--> | 0.33<!--m:curvature_noise_floor.px5.noise0.mean--> | 0.29<!--m:curvature_noise_floor.px5.noise0.05.mean--> | 0.35<!--m:curvature_noise_floor.px5.noise0.15.mean--> |
| 10<!--n:condition--> | 0.36<!--m:curvature_noise_floor.px10.noise0.mean--> | 0.37<!--m:curvature_noise_floor.px10.noise0.05.mean--> | 0.57<!--m:curvature_noise_floor.px10.noise0.15.mean--> |

Without noise the reading comes from the pixel grid. Rendered against the true
axis, the centerline at 5<!--n:condition--> and 10<!--n:condition--> nm pixels carries a ripple at the period of
the skeleton track's staircase, larger at 10<!--n:condition--> nm, where the fiber spans fewer
pixels; at 2<!--n:condition--> nm its sideways deviation is much smaller (W is 9.5<!--m:curvature_noise_floor.px2.width_px-->, 3.75<!--m:curvature_noise_floor.px5.width_px--> and
2.00<!--m:curvature_noise_floor.px10.width_px--> px at 2<!--n:condition-->, 5<!--n:condition--> and 10<!--n:condition--> nm pixels). Noise of 0.15<!--n:condition--> nm raised the mean at every pixel
size; 0.05<!--n:condition--> nm raised it at 2<!--n:condition--> and 10<!--n:condition--> nm pixels and left it slightly lower at
5<!--n:condition--> nm. Both
depend on the pixel size, so a difference in curvature between groups imaged at
different pixel sizes contains a difference in imaging; GUI03 warns when the
bundles it compares for curvature differ in pixel size.

### 4.14 Length at the free ends of a fiber

What the ends add to or take from the contour length was measured on single
straight fibers 600<!--c:scripts/measure_docs.py::END_LOSS_LENGTH_NM--> nm long lying inside the scan, with square ends and with
ends tapering to 0.3<!--n:value tried--> of the diameter over 20<!--n:value tried--> nm (experiment end_loss: a cylinder
of diameter 3<!--n:value tried--> nm under a 10<!--n:value tried--> nm apex, the background of the kink sweep with
0.05<!--n:value tried--> nm pixel noise, 3<!--c:scripts/measure_docs.py::len(END_LOSS_SEEDS)--> seeds per setting). Each end of the measured centerline was
projected onto the true axis. A positive deficit means that the measured
centerline stops short of the true end, a negative one that it runs past it.
Every scan traced the fiber as one piece (18<!--m:end_loss.single_fiber_runs--> of 18<!--m:end_loss.runs-->).

| Pixel size | Ends | Deficit per end | In apparent widths | Contour length error |
|---|---|---|---|---|
| 1<!--n:value tried--> nm | square | −0.5<!--m:end_loss.px1.taper0.end_deficit_nm_range[0]--> to +0.5<!--m:end_loss.px1.taper0.end_deficit_nm_range[1]--> nm | −0.04<!--m:end_loss.px1.taper0.end_deficit_w_range[0]--> to +0.04<!--m:end_loss.px1.taper0.end_deficit_w_range[1]--> | +0.07<!--m:end_loss.px1.taper0.length_error_percent_range[0]--> to +0.33<!--m:end_loss.px1.taper0.length_error_percent_range[1]--> % |
| 1<!--n:value tried--> nm | tapered | −5.4<!--m:end_loss.px1.taper20.end_deficit_nm_range[0]--> to +0.9<!--m:end_loss.px1.taper20.end_deficit_nm_range[1]--> nm | −0.49<!--m:end_loss.px1.taper20.end_deficit_w_range[0]--> to +0.08<!--m:end_loss.px1.taper20.end_deficit_w_range[1]--> | +0.03<!--m:end_loss.px1.taper20.length_error_percent_range[0]--> to +1.62<!--m:end_loss.px1.taper20.length_error_percent_range[1]--> % |
| 2<!--n:value tried--> nm | square | −0.8<!--m:end_loss.px2.taper0.end_deficit_nm_range[0]--> to +0.2<!--m:end_loss.px2.taper0.end_deficit_nm_range[1]--> nm | −0.07<!--m:end_loss.px2.taper0.end_deficit_w_range[0]--> to +0.02<!--m:end_loss.px2.taper0.end_deficit_w_range[1]--> | +0.25<!--m:end_loss.px2.taper0.length_error_percent_range[0]--> to +0.34<!--m:end_loss.px2.taper0.length_error_percent_range[1]--> % |
| 2<!--n:value tried--> nm | tapered | −2.6<!--m:end_loss.px2.taper20.end_deficit_nm_range[0]--> to +1.3<!--m:end_loss.px2.taper20.end_deficit_nm_range[1]--> nm | −0.24<!--m:end_loss.px2.taper20.end_deficit_w_range[0]--> to +0.12<!--m:end_loss.px2.taper20.end_deficit_w_range[1]--> | +0.03<!--m:end_loss.px2.taper20.length_error_percent_range[0]--> to +0.74<!--m:end_loss.px2.taper20.length_error_percent_range[1]--> % |
| 4<!--n:value tried--> nm | square | −3.3<!--m:end_loss.px4.taper0.end_deficit_nm_range[0]--> to +0.5<!--m:end_loss.px4.taper0.end_deficit_nm_range[1]--> nm | −0.30<!--m:end_loss.px4.taper0.end_deficit_w_range[0]--> to +0.05<!--m:end_loss.px4.taper0.end_deficit_w_range[1]--> | +0.47<!--m:end_loss.px4.taper0.length_error_percent_range[0]--> to +1.13<!--m:end_loss.px4.taper0.length_error_percent_range[1]--> % |
| 4<!--n:value tried--> nm | tapered | +1.0<!--m:end_loss.px4.taper20.end_deficit_nm_range[0]--> to +9.3<!--m:end_loss.px4.taper20.end_deficit_nm_range[1]--> nm | +0.10<!--m:end_loss.px4.taper20.end_deficit_w_range[0]--> to +0.85<!--m:end_loss.px4.taper20.end_deficit_w_range[1]--> | −1.67<!--m:end_loss.px4.taper20.length_error_percent_range[0]--> to −0.91<!--m:end_loss.px4.taper20.length_error_percent_range[1]--> % |

Rendered, at 1<!--n:value tried--> nm pixels the measured centerline of a tapered end continues past
the fiber's end into the image the probe spreads around it, and in one scan
bends off the axis there; at 4<!--n:value tried--> nm pixels the tapered end fades into the
background and the measured centerline stops before it; square ends stop
within a pixel of the true end. The error at an end is therefore not of one
sign: it depends on the pixel size and on how the fiber ends, and a real scan
does not show how its fibers end. These are free ends; an end cut at a
crossing is the case of §4.11.

### 4.15 Crest height under pixel noise

A fiber point-sampled from a cylinder 2<!--n:value tried--> nm in diameter dilated by a spherical
apex of radius 15<!--n:value tried--> nm was drawn straight at 20<!--n:value tried-->° to the rows and along an arc of
radius 4<!--n:value tried--> $W$, at the pixel sizes that give each apparent width below, with pixel
noise of 0<!--n:value tried-->, 0.05<!--n:value tried-->, 0.1<!--n:value tried--> and 0.2<!--n:value tried--> nm and 3<!--n:count--> seeds (experiment crest_noise). The default
centerline was placed on the pixel track of the true axis, and the median crest
height over the middle 60<!--n:definition--> % of the fiber was compared with the true height. On the
straight fiber, the difference in nm:

| Apparent width (px) | No noise | 0.05<!--n:value tried--> nm | 0.1<!--n:value tried--> nm | 0.2<!--n:value tried--> nm |
|---|---|---|---|---|
| 3<!--n:value tried--> | −0.064<!--m:crest_noise.line.W3.n0_nm--> | −0.045<!--m:crest_noise.line.W3.n0.05_nm--> | −0.039<!--m:crest_noise.line.W3.n0.1_nm--> | −0.001<!--m:crest_noise.line.W3.n0.2_nm--> |
| 5<!--n:value tried--> | −0.021<!--m:crest_noise.line.W5.n0_nm--> | −0.011<!--m:crest_noise.line.W5.n0.05_nm--> | +0.007<!--m:crest_noise.line.W5.n0.1_nm--> | +0.052<!--m:crest_noise.line.W5.n0.2_nm--> |
| 8<!--n:value tried--> | −0.008<!--m:crest_noise.line.W8.n0_nm--> | +0.006<!--m:crest_noise.line.W8.n0.05_nm--> | +0.029<!--m:crest_noise.line.W8.n0.1_nm--> | +0.086<!--m:crest_noise.line.W8.n0.2_nm--> |
| 16<!--n:value tried--> | −0.002<!--m:crest_noise.line.W16.n0_nm--> | +0.017<!--m:crest_noise.line.W16.n0.05_nm--> | +0.042<!--m:crest_noise.line.W16.n0.1_nm--> | +0.095<!--m:crest_noise.line.W16.n0.2_nm--> |
| 24<!--n:value tried--> | −0.001<!--m:crest_noise.line.W24.n0_nm--> | +0.026<!--m:crest_noise.line.W24.n0.05_nm--> | +0.058<!--m:crest_noise.line.W24.n0.1_nm--> | +0.172<!--m:crest_noise.line.W24.n0.2_nm--> |

The crest of each section is the largest of the samples near its top, and with
noise that lies above the top they scatter around, by more the flatter the top:
the crest read high by more the noisier the scan and the wider the fiber, up to
+0.172<!--m:crest_noise.line.W24.n0.2_nm--> nm on the straight fiber and +0.176<!--m:crest_noise.arc.W24.n0.2_nm--> nm on the arc at 24<!--n:value tried--> px and 0.2<!--n:value tried--> nm. At
0.05<!--n:value tried--> nm noise, a fortieth of the height, the largest difference was −0.045<!--m:crest_noise.line.W3.n0.05_nm--> nm, on
the straight fiber at 3<!--n:value tried--> px, where the pixel grid limits the height (§1.9).

### 4.16 Apparent width under pixel noise

The straight fiber of §4.15 at apparent widths of 8<!--n:value tried--> to 32<!--n:value tried--> px and pixel noise of
0.05<!--n:value tried--> to 0.3<!--n:value tried--> nm, 3<!--n:count--> seeds each (experiment width_noise): the width `place_centerline`
measured, in px, and in brackets the share of centerline points located on their
own cross-section:

| Apparent width (px) | 0.05<!--n:value tried--> nm | 0.1<!--n:value tried--> nm | 0.15<!--n:value tried--> nm | 0.2<!--n:value tried--> nm | 0.3<!--n:value tried--> nm |
|---|---|---|---|---|---|
| 8<!--n:value tried--> | 7.75<!--m:width_noise.W8.n0.05.width_px--> (100<!--m:width_noise.W8.n0.05.located_percent--> %) | 7.75<!--m:width_noise.W8.n0.1.width_px--> (100<!--m:width_noise.W8.n0.1.located_percent--> %) | 7.75<!--m:width_noise.W8.n0.15.width_px--> (100<!--m:width_noise.W8.n0.15.located_percent--> %) | 7.75<!--m:width_noise.W8.n0.2.width_px--> (100<!--m:width_noise.W8.n0.2.located_percent--> %) | 7.75<!--m:width_noise.W8.n0.3.width_px--> (100<!--m:width_noise.W8.n0.3.located_percent--> %) |
| 16<!--n:value tried--> | 15.75<!--m:width_noise.W16.n0.05.width_px--> (100<!--m:width_noise.W16.n0.05.located_percent--> %) | 15.92<!--m:width_noise.W16.n0.1.width_px--> (100<!--m:width_noise.W16.n0.1.located_percent--> %) | 15.92<!--m:width_noise.W16.n0.15.width_px--> (100<!--m:width_noise.W16.n0.15.located_percent--> %) | 14.50<!--m:width_noise.W16.n0.2.width_px--> (100<!--m:width_noise.W16.n0.2.located_percent--> %) | 13.92<!--m:width_noise.W16.n0.3.width_px--> (100<!--m:width_noise.W16.n0.3.located_percent--> %) |
| 24<!--n:value tried--> | 23.75<!--m:width_noise.W24.n0.05.width_px--> (100<!--m:width_noise.W24.n0.05.located_percent--> %) | 23.75<!--m:width_noise.W24.n0.1.width_px--> (100<!--m:width_noise.W24.n0.1.located_percent--> %) | 13.50<!--m:width_noise.W24.n0.15.width_px--> (0<!--m:width_noise.W24.n0.15.located_percent--> %) | 12.17<!--m:width_noise.W24.n0.2.width_px--> (0<!--m:width_noise.W24.n0.2.located_percent--> %) | 9.46<!--m:width_noise.W24.n0.3.width_px--> (10<!--m:width_noise.W24.n0.3.located_percent--> %) |
| 32<!--n:value tried--> | 31.83<!--m:width_noise.W32.n0.05.width_px--> (100<!--m:width_noise.W32.n0.05.located_percent--> %) | 31.75<!--m:width_noise.W32.n0.1.width_px--> (100<!--m:width_noise.W32.n0.1.located_percent--> %) | 10.33<!--m:width_noise.W32.n0.15.width_px--> (2<!--m:width_noise.W32.n0.15.located_percent--> %) | 8.33<!--m:width_noise.W32.n0.2.width_px--> (34<!--m:width_noise.W32.n0.2.located_percent--> %) | 6.00<!--m:width_noise.W32.n0.3.width_px--> (59<!--m:width_noise.W32.n0.3.located_percent--> %) |

From 0.15<!--n:value tried--> nm of noise on, the widths of 24<!--n:value tried--> and 32<!--n:value tried--> px were read at about half or
less, and few of the points were located. When the first range of ±12<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_SEARCH_PX--> px is
shorter than 1.25<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_RANGE_MIN_WIDTHS--> widths, the profiles are read again over a longer range, and that
reading is kept only when most of its sections hold a single crest
(`centerline.measure_apparent_width`); a noise peak rising more than a tenth of
the crest above the base fails that test, so the narrower first reading, whose base lies on the
fiber's skirt, is kept. Every length of the centerline placement and the kink
rule is a multiple of $W$, so on such a scan both work at the wrong scale.

### 4.17 The noise warning

`pipeline.noise_warnings` warns when the median calibrated height under the
skeleton is less than 20<!--c:afm_nanofiber_analyzer/pipeline.py::MIN_FIBER_SNR--> times the pixel noise of the calibrated background
(`pipeline.fiber_snr`): 1.4826<!--n:definition--> times the median absolute deviation of the differences
between horizontally adjacent pixels more than 4<!--c:afm_nanofiber_analyzer/pipeline.py::_NOISE_MASK_MARGIN_PX--> px from the binarized mask,
divided by $\sqrt{2}$. The limit was set from §4.15–§4.16: with the noise at a
twentieth of the height, the crest read at most +0.061<!--m:crest_noise.arc.W24.n0.1_nm--> nm high (the arc at 24<!--n:value tried--> px) and every
width held, and with more noise the crests read higher and the widths of 24<!--n:value tried-->
and 32<!--n:value tried--> px collapsed.

On the three bundled scans the ratio was 42–406<!--m:noise_warning.inputs.snr_range--> (experiment noise_warning), so
none was warned. The straight fiber of §4.15 was analyzed through the whole
pipeline. At 8<!--n:value tried--> px the warning was raised from 0.1<!--n:value tried--> nm of noise on (ratio read
19.6<!--m:noise_warning.W8.n0.1.default.snr-->) and not at 0.05<!--n:value tried--> nm (39.6<!--m:noise_warning.W8.n0.05.default.snr-->). At 24<!--n:value tried--> px the default analysis
traced nothing at any noise: background calibration removed the fiber (§1.8, viewed
on the calibrated image) and `background_warnings` reported that no width could
be measured. With `tophat` at three widths, the setting that warning suggests,
the fiber was traced at 0.05<!--n:value tried--> nm with a width of 23.75<!--m:noise_warning.W24.n0.05.tophat.width_px--> px and no warning; from
0.1<!--n:value tried--> nm on the warning was raised (ratio 18.1<!--m:noise_warning.W24.n0.1.tophat.snr--> and below), no width could be
measured for most components and the skeleton held 585<!--m:noise_warning.W24.n0.3.tophat.skeleton_px--> to 870<!--m:noise_warning.W24.n0.15.tophat.skeleton_px--> pixels
against 362<!--m:noise_warning.W24.n0.05.tophat.skeleton_px--> at 0.05<!--n:value tried--> nm.

### 4.18 How low a kink threshold means anything

On the kink-free
synthetic fibers of the sweep (straight, arc and sine, at designed widths 5<!--n:value tried-->, 8<!--n:value tried-->
and 16<!--n:value tried--> px, pixel noise 0.05<!--n:value tried--> and 0.15<!--n:value tried--> nm, 2<!--n:value tried--> seeds), every line was judged again
at a threshold of 1<!--n:value tried-->° of excess turning (experiment weak_bend_noise). The excess of the bends found
had a 95<!--n:definition-->th percentile of 13.0<!--m:weak_bend_noise.excess_p95_deg-->° and a 99<!--n:definition-->th of 17.3<!--m:weak_bend_noise.excess_p99_deg-->°, and per micrometre of
contour 6.5<!--m:weak_bend_noise.per_um_at_least_10--> bends reached 10<!--n:value tried-->°, 0.21<!--m:weak_bend_noise.per_um_at_least_20--> reached 20<!--n:value tried-->° and 0<!--m:weak_bend_noise.per_um_at_least_30--> reached 30<!--n:value tried-->°. These
fibers have no kink, so a threshold in that range would count those bends as
kinks on them.

### 4.19 The kink rule against two people's marks

Two authors of this software, A and B, marked kinks on the three bundled scans,
each working independently of the other; the marks are in
`docs/data/human_kink_marks.csv`. Neither had seen any of the detector's output
before marking. They saw the calibrated height image with the traced
centerlines drawn over it and no detector kinks, and called each mark clear or
ambiguous. Every mark is taken as correct. The images they marked came
from an analysis by earlier code (bundle format 1.5<!--n:bundle format version-->), whose skeleton differs from
the current analysis, so the marks are compared with the current analysis by
position. No setting of the rule was chosen by its score on these marks, but
the scans are the ones the rule was developed on (§4.4), so this is not a test
on held-out scans (experiment kink_reference_human).

Two people's marks are at the same place when they pair one to one, nearest
first, within the scan's median apparent width $W$. Dice pairs the clear marks
alone and is twice the pairs over the sum of the two counts.

| Scan | $W$ (px) | A's clear marks | B's clear marks | Same place | Both clear | Clear for one, ambiguous for the other | Both ambiguous | Only A | Only B | Dice of the clear marks |
|---|---|---|---|---|---|---|---|---|---|---|
| higher-plant TOC | 7.6<!--m:kink_reference_human.hplantTOC.width_px--> | 5<!--m:kink_reference_human.hplantTOC.agree.clear_a--> | 6<!--m:kink_reference_human.hplantTOC.agree.clear_b--> | 5<!--m:kink_reference_human.hplantTOC.agree.same_place--> | 4<!--m:kink_reference_human.hplantTOC.agree.both_clear--> | 1<!--m:kink_reference_human.hplantTOC.agree.kinds_differ--> | 0<!--m:kink_reference_human.hplantTOC.agree.both_ambiguous--> | 0<!--m:kink_reference_human.hplantTOC.agree.only_a--> | 7<!--m:kink_reference_human.hplantTOC.agree.only_b--> | 0.73<!--m:kink_reference_human.hplantTOC.agree.clear_dice--> |
| tunicate CNF | 8.0<!--m:kink_reference_human.tunicate.width_px--> | 62<!--m:kink_reference_human.tunicate.agree.clear_a--> | 94<!--m:kink_reference_human.tunicate.agree.clear_b--> | 71<!--m:kink_reference_human.tunicate.agree.same_place--> | 61<!--m:kink_reference_human.tunicate.agree.both_clear--> | 8<!--m:kink_reference_human.tunicate.agree.kinds_differ--> | 2<!--m:kink_reference_human.tunicate.agree.both_ambiguous--> | 0<!--m:kink_reference_human.tunicate.agree.only_a--> | 40<!--m:kink_reference_human.tunicate.agree.only_b--> | 0.78<!--m:kink_reference_human.tunicate.agree.clear_dice--> |
| Bruker NDTOC | 8.6<!--m:kink_reference_human.NDTOC.width_px--> | 13<!--m:kink_reference_human.NDTOC.agree.clear_a--> | 22<!--m:kink_reference_human.NDTOC.agree.clear_b--> | 21<!--m:kink_reference_human.NDTOC.agree.same_place--> | 11<!--m:kink_reference_human.NDTOC.agree.both_clear--> | 6<!--m:kink_reference_human.NDTOC.agree.kinds_differ--> | 4<!--m:kink_reference_human.NDTOC.agree.both_ambiguous--> | 2<!--m:kink_reference_human.NDTOC.agree.only_a--> | 11<!--m:kink_reference_human.NDTOC.agree.only_b--> | 0.63<!--m:kink_reference_human.NDTOC.agree.clear_dice--> |
| all | — | 80<!--m:kink_reference_human.all.agree.clear_a--> | 122<!--m:kink_reference_human.all.agree.clear_b--> | 97<!--m:kink_reference_human.all.agree.same_place--> | 76<!--m:kink_reference_human.all.agree.both_clear--> | 15<!--m:kink_reference_human.all.agree.kinds_differ--> | 6<!--m:kink_reference_human.all.agree.both_ambiguous--> | 2<!--m:kink_reference_human.all.agree.only_a--> | 58<!--m:kink_reference_human.all.agree.only_b--> | 0.75<!--m:kink_reference_human.all.agree.clear_dice--> |

The rule was scored at the defaults by the procedure of §4.4 against three
references: A's marks, B's marks, and the marks both call clear, where every
other mark of either person counts as ambiguous and a pair sits at its midpoint.
Merged means that the only reported bend within $W$ had already matched another
clear mark. The last column counts reported bends within $W$ of a mark that is
not clear in that reference. The rule reported 139<!--m:kink_reference_human.all.detections--> bends.

| Reference | Scan | Clear marks | Found | Found 1–2<!--n:definition--> widths from the mark | Merged | Missed | Unmatched | Near a mark not clear |
|---|---|---|---|---|---|---|---|---|
| A's clear marks | higher-plant TOC | 5<!--m:kink_reference_human.hplantTOC.A.ref--> | 4<!--m:kink_reference_human.hplantTOC.A.found--> | 0<!--m:kink_reference_human.hplantTOC.A.displaced--> | 0<!--m:kink_reference_human.hplantTOC.A.merged--> | 1<!--m:kink_reference_human.hplantTOC.A.missed--> | 3<!--m:kink_reference_human.hplantTOC.A.false--> | 0<!--m:kink_reference_human.hplantTOC.A.exempt--> |
| A's clear marks | tunicate CNF | 62<!--m:kink_reference_human.tunicate.A.ref--> | 48<!--m:kink_reference_human.tunicate.A.found--> | 3<!--m:kink_reference_human.tunicate.A.displaced--> | 3<!--m:kink_reference_human.tunicate.A.merged--> | 8<!--m:kink_reference_human.tunicate.A.missed--> | 12<!--m:kink_reference_human.tunicate.A.false--> | 6<!--m:kink_reference_human.tunicate.A.exempt--> |
| A's clear marks | Bruker NDTOC | 13<!--m:kink_reference_human.NDTOC.A.ref--> | 13<!--m:kink_reference_human.NDTOC.A.found--> | 0<!--m:kink_reference_human.NDTOC.A.displaced--> | 0<!--m:kink_reference_human.NDTOC.A.merged--> | 0<!--m:kink_reference_human.NDTOC.A.missed--> | 44<!--m:kink_reference_human.NDTOC.A.false--> | 6<!--m:kink_reference_human.NDTOC.A.exempt--> |
| A's clear marks | all | 80<!--m:kink_reference_human.all.A.ref--> | 65<!--m:kink_reference_human.all.A.found--> | 3<!--m:kink_reference_human.all.A.displaced--> | 3<!--m:kink_reference_human.all.A.merged--> | 9<!--m:kink_reference_human.all.A.missed--> | 59<!--m:kink_reference_human.all.A.false--> | 12<!--m:kink_reference_human.all.A.exempt--> |
| B's clear marks | higher-plant TOC | 6<!--m:kink_reference_human.hplantTOC.B.ref--> | 4<!--m:kink_reference_human.hplantTOC.B.found--> | 0<!--m:kink_reference_human.hplantTOC.B.displaced--> | 0<!--m:kink_reference_human.hplantTOC.B.merged--> | 2<!--m:kink_reference_human.hplantTOC.B.missed--> | 1<!--m:kink_reference_human.hplantTOC.B.false--> | 2<!--m:kink_reference_human.hplantTOC.B.exempt--> |
| B's clear marks | tunicate CNF | 94<!--m:kink_reference_human.tunicate.B.ref--> | 63<!--m:kink_reference_human.tunicate.B.found--> | 3<!--m:kink_reference_human.tunicate.B.displaced--> | 4<!--m:kink_reference_human.tunicate.B.merged--> | 24<!--m:kink_reference_human.tunicate.B.missed--> | 0<!--m:kink_reference_human.tunicate.B.false--> | 3<!--m:kink_reference_human.tunicate.B.exempt--> |
| B's clear marks | Bruker NDTOC | 22<!--m:kink_reference_human.NDTOC.B.ref--> | 15<!--m:kink_reference_human.NDTOC.B.found--> | 0<!--m:kink_reference_human.NDTOC.B.displaced--> | 0<!--m:kink_reference_human.NDTOC.B.merged--> | 7<!--m:kink_reference_human.NDTOC.B.missed--> | 44<!--m:kink_reference_human.NDTOC.B.false--> | 4<!--m:kink_reference_human.NDTOC.B.exempt--> |
| B's clear marks | all | 122<!--m:kink_reference_human.all.B.ref--> | 82<!--m:kink_reference_human.all.B.found--> | 3<!--m:kink_reference_human.all.B.displaced--> | 4<!--m:kink_reference_human.all.B.merged--> | 33<!--m:kink_reference_human.all.B.missed--> | 45<!--m:kink_reference_human.all.B.false--> | 9<!--m:kink_reference_human.all.B.exempt--> |
| marks both call clear | higher-plant TOC | 4<!--m:kink_reference_human.hplantTOC.both.ref--> | 4<!--m:kink_reference_human.hplantTOC.both.found--> | 0<!--m:kink_reference_human.hplantTOC.both.displaced--> | 0<!--m:kink_reference_human.hplantTOC.both.merged--> | 0<!--m:kink_reference_human.hplantTOC.both.missed--> | 1<!--m:kink_reference_human.hplantTOC.both.false--> | 2<!--m:kink_reference_human.hplantTOC.both.exempt--> |
| marks both call clear | tunicate CNF | 61<!--m:kink_reference_human.tunicate.both.ref--> | 49<!--m:kink_reference_human.tunicate.both.found--> | 2<!--m:kink_reference_human.tunicate.both.displaced--> | 2<!--m:kink_reference_human.tunicate.both.merged--> | 8<!--m:kink_reference_human.tunicate.both.missed--> | 0<!--m:kink_reference_human.tunicate.both.false--> | 18<!--m:kink_reference_human.tunicate.both.exempt--> |
| marks both call clear | Bruker NDTOC | 11<!--m:kink_reference_human.NDTOC.both.ref--> | 11<!--m:kink_reference_human.NDTOC.both.found--> | 0<!--m:kink_reference_human.NDTOC.both.displaced--> | 0<!--m:kink_reference_human.NDTOC.both.merged--> | 0<!--m:kink_reference_human.NDTOC.both.missed--> | 42<!--m:kink_reference_human.NDTOC.both.false--> | 10<!--m:kink_reference_human.NDTOC.both.exempt--> |
| marks both call clear | all | 76<!--m:kink_reference_human.all.both.ref--> | 64<!--m:kink_reference_human.all.both.found--> | 2<!--m:kink_reference_human.all.both.displaced--> | 2<!--m:kink_reference_human.all.both.merged--> | 8<!--m:kink_reference_human.all.both.missed--> | 43<!--m:kink_reference_human.all.both.false--> | 30<!--m:kink_reference_human.all.both.exempt--> |

Under every reference the unmatched bends are mostly on the Bruker NDTOC scan:
42<!--m:kink_reference_human.NDTOC.both.false--> of the 43<!--m:kink_reference_human.all.both.false--> against the marks both call clear, on a scan where all
11<!--m:kink_reference_human.NDTOC.both.ref--> of those marks were found.

Each missed mark is sorted below by the first test it passes: no centerline
within $W$; within the end margin of 1.5<!--c:afm_nanofiber_analyzer/kink_detector.py::END_MARGIN_WIDTHS--> W of its centerline, where the rule
judges no bend; within $W$ of the image edge; within 2<!--n:definition--> W of a branch point;
within 1.5<!--n:definition--> W of another clear mark; otherwise elsewhere. No missed mark stopped
at the image edge or branch-point test under any reference.

| Reference | Missed | No centerline within $W$ | Within the end margin | Near another clear mark | Elsewhere |
|---|---|---|---|---|---|
| A's clear marks | 9<!--m:kink_reference_human.all.A.missed--> | 0<!--m:kink_reference_human.all.A.missed_no_centerline--> | 9<!--m:kink_reference_human.all.A.missed_near_end--> | 0<!--m:kink_reference_human.all.A.missed_near_mark--> | 0<!--m:kink_reference_human.all.A.missed_elsewhere--> |
| B's clear marks | 33<!--m:kink_reference_human.all.B.missed--> | 7<!--m:kink_reference_human.all.B.missed_no_centerline--> | 15<!--m:kink_reference_human.all.B.missed_near_end--> | 2<!--m:kink_reference_human.all.B.missed_near_mark--> | 9<!--m:kink_reference_human.all.B.missed_elsewhere--> |
| marks both call clear | 8<!--m:kink_reference_human.all.both.missed--> | 0<!--m:kink_reference_human.all.both.missed_no_centerline--> | 7<!--m:kink_reference_human.all.both.missed_near_end--> | 1<!--m:kink_reference_human.all.both.missed_near_mark--> | 0<!--m:kink_reference_human.all.both.missed_elsewhere--> |

Of the 53<!--m:kink_reference_human.all.ai.clear--> clear kinks of the visual reference of §4.4, 43<!--m:kink_reference_human.all.ai.by_a--> have a clear mark of A within
$W$, 50<!--m:kink_reference_human.all.ai.by_b--> a clear mark of B, and 43<!--m:kink_reference_human.all.ai.by_both--> a mark both call clear.

The polyline rule kept for bundles of format 1.0<!--n:bundle format version--> (§4.4:
`KinkDetector.kinks_and_decomposed_from_track`, `kink_decompose_px` = 3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kink_decompose_px--> px,
`kinkangle_deg` = 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->°), which includes the test that a bend exceed the angular
error of its vertex ([the algorithms](algorithms.md) §4.6), was applied to the
skeleton tracks of the same fibers. It reported 149<!--m:kink_reference_polyline.all.detections--> bends and scored as follows
(experiment kink_reference_polyline), beside the totals of the excess-turning
rule from the table above:

| Reference | Rule | Clear marks | Found | Found 1–2<!--n:definition--> widths from the mark | Merged | Missed | Unmatched |
|---|---|---|---|---|---|---|---|
| A's clear marks | excess turning, on the centerline | 80<!--m:kink_reference_human.all.A.ref--> | 65<!--m:kink_reference_human.all.A.found--> | 3<!--m:kink_reference_human.all.A.displaced--> | 3<!--m:kink_reference_human.all.A.merged--> | 9<!--m:kink_reference_human.all.A.missed--> | 59<!--m:kink_reference_human.all.A.false--> |
| A's clear marks | polyline, on the skeleton track | 80<!--m:kink_reference_polyline.all.A.ref--> | 70<!--m:kink_reference_polyline.all.A.found--> | 1<!--m:kink_reference_polyline.all.A.displaced--> | 1<!--m:kink_reference_polyline.all.A.merged--> | 8<!--m:kink_reference_polyline.all.A.missed--> | 67<!--m:kink_reference_polyline.all.A.false--> |
| B's clear marks | excess turning, on the centerline | 122<!--m:kink_reference_human.all.B.ref--> | 82<!--m:kink_reference_human.all.B.found--> | 3<!--m:kink_reference_human.all.B.displaced--> | 4<!--m:kink_reference_human.all.B.merged--> | 33<!--m:kink_reference_human.all.B.missed--> | 45<!--m:kink_reference_human.all.B.false--> |
| B's clear marks | polyline, on the skeleton track | 122<!--m:kink_reference_polyline.all.B.ref--> | 81<!--m:kink_reference_polyline.all.B.found--> | 5<!--m:kink_reference_polyline.all.B.displaced--> | 7<!--m:kink_reference_polyline.all.B.merged--> | 29<!--m:kink_reference_polyline.all.B.missed--> | 53<!--m:kink_reference_polyline.all.B.false--> |
| marks both call clear | excess turning, on the centerline | 76<!--m:kink_reference_human.all.both.ref--> | 64<!--m:kink_reference_human.all.both.found--> | 2<!--m:kink_reference_human.all.both.displaced--> | 2<!--m:kink_reference_human.all.both.merged--> | 8<!--m:kink_reference_human.all.both.missed--> | 43<!--m:kink_reference_human.all.both.false--> |
| marks both call clear | polyline, on the skeleton track | 76<!--m:kink_reference_polyline.all.both.ref--> | 66<!--m:kink_reference_polyline.all.both.found--> | 2<!--m:kink_reference_polyline.all.both.displaced--> | 2<!--m:kink_reference_polyline.all.both.merged--> | 6<!--m:kink_reference_polyline.all.both.missed--> | 52<!--m:kink_reference_polyline.all.both.false--> |

Under every reference the polyline rule reports more unmatched bends, 8<!--x:67 - 59-->, 8<!--x:53 - 45-->
and 9<!--x:52 - 43--> more against A's, B's and both people's marks, while it finds 5<!--x:70 - 65--> more,
1<!--x:82 - 81--> fewer and 2<!--x:66 - 64--> more clear marks. The gap in found kinks that §4.4 shows against the visual reference,
on which the excess-turning rule and its centerline were chosen, does not
appear against these marks. §4.21 compares the two rules at other pixel sizes.

### 4.20 Neighbouring bends in the flanks of a clear kink

The rule reads each flank's turning as an average over the flank, so another
bend inside a flank is read as an even curving ([the algorithms](algorithms.md) §4.3).
At each of the 76<!--m:kink_neighbour_flanks.marks--> kinks both people called clear (§4.19), each flank's turning
over its length $W$ was read on the nearest centerline, in the window's sense,
at the position of the largest window turning within $W/2$ of the mark; a flank
turns the same way or the other way when it turns by more than 10<!--n:definition-->° in that
sense. 9<!--m:kink_neighbour_flanks.near_end--> marks lie within the end margin and 0<!--m:kink_neighbour_flanks.no_centerline--> have no centerline within $W$
(experiment kink_neighbour_flanks).

| Flanks | Clear kinks | Found by the rule |
|---|---|---|
| one turns the other way | 32<!--m:kink_neighbour_flanks.one_other--> | 31<!--m:kink_neighbour_flanks.one_other_found--> |
| both turn the same way | 5<!--m:kink_neighbour_flanks.both_same--> | 4<!--m:kink_neighbour_flanks.both_same_found--> |
| otherwise | 30<!--m:kink_neighbour_flanks.otherwise--> | 29<!--m:kink_neighbour_flanks.otherwise_found--> |

### 4.21 The kink rules at other pixel sizes

The lengths of the excess-turning rule are multiples of $W$, while the polyline
rule of §4.19 splits the skeleton track at a fixed `kink_decompose_px`. To see
what that does, each bundled scan was resampled over the same field: at factor
0.5<!--n:value tried--> each 2<!--n:definition-->×2<!--n:definition--> block of the raw scan was averaged, and at factor 2<!--n:value tried--> the raw scan was
interpolated (cubic) and white noise at the level of its calibrated
background added. Every `ProcParams` setting counted in pixels was multiplied
by the factor (areas by its square), so the segmentation stays comparable and
the difference is the kink rule. The marks two people made were moved to the
resampled grid and the rules scored against the marks both call clear, as in
§4.19 (experiment kink_pixel_size). Each cell reads found / missed / unmatched;
factor 1<!--n:value tried--> is the analysis of §4.19.

| Factor | $W$ (px): higher-plant TOC, tunicate CNF, Bruker NDTOC | Excess turning, on the centerline | Polyline, `kink_decompose_px` = 3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kink_decompose_px--> px | Polyline, 3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kink_decompose_px--> px × the factor |
|---|---|---|---|---|
| 0.5<!--n:value tried--> | 4.0<!--m:kink_pixel_size.x0.5.hplantTOC.width_px-->, 4.25<!--m:kink_pixel_size.x0.5.tunicate.width_px-->, 4.25<!--m:kink_pixel_size.x0.5.NDTOC.width_px--> | 60<!--m:kink_pixel_size.x0.5.excess.found--> / 14<!--m:kink_pixel_size.x0.5.excess.missed--> / 53<!--m:kink_pixel_size.x0.5.excess.false--> | 44<!--m:kink_pixel_size.x0.5.polyline.found--> / 27<!--m:kink_pixel_size.x0.5.polyline.missed--> / 28<!--m:kink_pixel_size.x0.5.polyline.false--> | 58<!--m:kink_pixel_size.x0.5.polyline_scaled.found--> / 12<!--m:kink_pixel_size.x0.5.polyline_scaled.missed--> / 69<!--m:kink_pixel_size.x0.5.polyline_scaled.false--> |
| 1<!--n:value tried--> | 7.625<!--m:kink_pixel_size.x1.hplantTOC.width_px-->, 8.0<!--m:kink_pixel_size.x1.tunicate.width_px-->, 8.625<!--m:kink_pixel_size.x1.NDTOC.width_px--> | 64<!--m:kink_pixel_size.x1.excess.found--> / 8<!--m:kink_pixel_size.x1.excess.missed--> / 43<!--m:kink_pixel_size.x1.excess.false--> | 66<!--m:kink_pixel_size.x1.polyline.found--> / 6<!--m:kink_pixel_size.x1.polyline.missed--> / 52<!--m:kink_pixel_size.x1.polyline.false--> | 66<!--m:kink_pixel_size.x1.polyline_scaled.found--> / 6<!--m:kink_pixel_size.x1.polyline_scaled.missed--> / 52<!--m:kink_pixel_size.x1.polyline_scaled.false--> |
| 2<!--n:value tried--> | 15.5<!--m:kink_pixel_size.x2.hplantTOC.width_px-->, 16.0<!--m:kink_pixel_size.x2.tunicate.width_px-->, 17.0<!--m:kink_pixel_size.x2.NDTOC.width_px--> | 60<!--m:kink_pixel_size.x2.excess.found--> / 11<!--m:kink_pixel_size.x2.excess.missed--> / 31<!--m:kink_pixel_size.x2.excess.false--> | 62<!--m:kink_pixel_size.x2.polyline.found--> / 11<!--m:kink_pixel_size.x2.polyline.missed--> / 166<!--m:kink_pixel_size.x2.polyline.false--> | 59<!--m:kink_pixel_size.x2.polyline_scaled.found--> / 13<!--m:kink_pixel_size.x2.polyline_scaled.missed--> / 34<!--m:kink_pixel_size.x2.polyline_scaled.false--> |

With `kink_decompose_px` left at 3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kink_decompose_px--> px, the polyline rule missed 27<!--m:kink_pixel_size.x0.5.polyline.missed--> of the 76<!--m:kink_pixel_size.x0.5.polyline.ref--> marks at
factor 0.5<!--n:value tried--> and reported 166<!--m:kink_pixel_size.x2.polyline.false--> unmatched bends at factor 2<!--n:value tried-->. On the tunicate scan,
rendered over the calibrated image, the bends it missed at factor 0.5<!--n:value tried--> include
clear corners of fibers lying apart from others, and the unmatched bends at
factor 2<!--n:value tried--> lie on the pixel-scale wiggles of the skeleton track along wide fibers
and where the skeleton splits inside one. With `kink_decompose_px` multiplied
by the factor, the polyline rule found and missed within 2<!--x:max(60 - 58, 14 - 12, 60 - 59, 13 - 11)--> marks of the
excess-turning rule, whose settings were not changed, and reported 69<!--m:kink_pixel_size.x0.5.polyline_scaled.false--> and 34<!--m:kink_pixel_size.x2.polyline_scaled.false-->
unmatched bends against its 53<!--m:kink_pixel_size.x0.5.excess.false--> and 31<!--m:kink_pixel_size.x2.excess.false--> at factors 0.5<!--n:value tried--> and 2<!--n:value tried-->.

The rules were scored on the same fibers at each factor, but the fibers traced
differ between factors on the Bruker NDTOC scan: 121<!--m:kink_pixel_size.x0.5.NDTOC.fibers-->, 142<!--m:kink_pixel_size.x1.NDTOC.fibers--> and 96<!--m:kink_pixel_size.x2.NDTOC.fibers--> at factors
0.5<!--n:value tried-->, 1<!--n:value tried--> and 2<!--n:value tried-->, against 63<!--m:kink_pixel_size.x0.5.tunicate.fibers--> at every factor on the tunicate scan. The resampled
scans are made from the bundled ones, not recorded at another pixel size.

### 4.22 Curvature of an arc against the window

`measure.fiber_mean_curvature` measures the turning over a window of arc,
100<!--c:afm_nanofiber_analyzer/measure.py::DEFAULT_CURVATURE_WINDOW_NM--> nm by default (GUI03's "Curvature window"). Circular arcs of radius 80<!--n:condition-->,
150<!--n:condition-->, 250<!--n:condition--> and 400<!--n:condition--> nm were imaged at 2<!--n:condition--> nm pixels, 3<!--n:condition--> seeds each, and analyzed at the
defaults; every arc was traced as one fiber. The table gives the curvature of
that fiber divided by the true curvature $1/R$, averaged over the seeds, on its
centerline and on its skeleton track (experiment curvature_window_arcs):

| Radius (nm) | Centerline, 100<!--n:condition--> nm window | Centerline, 50<!--n:condition--> nm | Centerline, 20<!--n:condition--> nm | Skeleton track, 20<!--n:condition--> nm |
|---|---|---|---|---|
| 80<!--n:condition--> | 1.002<!--m:curvature_window_arcs.r80.w100_ratio--> | 0.999<!--m:curvature_window_arcs.r80.w50_ratio--> | 1.001<!--m:curvature_window_arcs.r80.w20_ratio--> | 1.074<!--m:curvature_window_arcs.r80.skeleton_w20_ratio--> |
| 150<!--n:condition--> | 0.999<!--m:curvature_window_arcs.r150.w100_ratio--> | 1.000<!--m:curvature_window_arcs.r150.w50_ratio--> | 0.998<!--m:curvature_window_arcs.r150.w20_ratio--> | 1.417<!--m:curvature_window_arcs.r150.skeleton_w20_ratio--> |
| 250<!--n:condition--> | 0.999<!--m:curvature_window_arcs.r250.w100_ratio--> | 0.998<!--m:curvature_window_arcs.r250.w50_ratio--> | 1.010<!--m:curvature_window_arcs.r250.w20_ratio--> | 2.039<!--m:curvature_window_arcs.r250.skeleton_w20_ratio--> |
| 400<!--n:condition--> | 0.999<!--m:curvature_window_arcs.r400.w100_ratio--> | 0.997<!--m:curvature_window_arcs.r400.w50_ratio--> | 1.111<!--m:curvature_window_arcs.r400.w20_ratio--> | 3.231<!--m:curvature_window_arcs.r400.skeleton_w20_ratio--> |

On the centerline the 100<!--n:condition--> and 50<!--n:condition--> nm windows read within 0.2<!--m:curvature_window_arcs.centerline_w100.max_error_percent--> % and
0.3<!--m:curvature_window_arcs.centerline_w50.max_error_percent--> % of $1/R$, and a 20<!--n:condition--> nm window read the 400<!--n:condition--> nm arc as 1.11<!--m:curvature_window_arcs.centerline_w20.r400_ratio--> times as curved
as it is. On the skeleton track, whose steps are orthogonal or diagonal only, a
20<!--n:condition--> nm window read 1.07–3.23<!--m:curvature_window_arcs.skeleton_w20.ratio_range--> times $1/R$, more the gentler the arc.

## 5. Stripe-noise screening

### 5.1 The step threshold

`stripe_noise.evaluate_scan_lines` flags the boundary between two scan lines
whose median heights differ by more than 3<!--c:afm_nanofiber_analyzer/stripe_noise.py::DEFAULT_STEP_THRESHOLD_NM--> nm. On the raw heights of each test
input, as GUI01 screens them (experiment stripe_threshold):

| Input | Flagged boundaries | Smallest flagged step (nm) | Largest unflagged step (nm) | Unflagged steps, percentile 99<!--n:definition--> (nm) |
|---|---|---|---|---|
| tunicate CNF | 0<!--m:stripe_threshold.tunicate.flagged--> | — | 2.71<!--m:stripe_threshold.tunicate.unflagged_max_step_nm--> | 1.24<!--m:stripe_threshold.tunicate.unflagged_p99_step_nm--> |
| higher-plant TOC | 2<!--m:stripe_threshold.hplantTOC.flagged--> | 5.53<!--m:stripe_threshold.hplantTOC.flagged_min_step_nm--> | 0.21<!--m:stripe_threshold.hplantTOC.unflagged_max_step_nm--> | 0.13<!--m:stripe_threshold.hplantTOC.unflagged_p99_step_nm--> |
| Bruker NDTOC | 0<!--m:stripe_threshold.NDTOC.flagged--> | — | 0.23<!--m:stripe_threshold.NDTOC.unflagged_max_step_nm--> | 0.18<!--m:stripe_threshold.NDTOC.unflagged_p99_step_nm--> |

Rendered, the two flagged boundaries of the higher-plant scan enclose rows
displaced across the whole width, a feedback glitch. The largest unflagged
step, on the tunicate scan, is not a glitch. That raw scan is steeply tilted
along each line, so a line's median is the height at whichever column holds the
middle-ranked value, and material crossing a few lines moves that column; with a
plane removed, the heights show no band there. On that scan the threshold sits
only 0.29<!--x:3 - 2.70925--> nm above a step that is not a glitch.

## 6. The isolation test of GUI04

### 6.1 The frame

`measure.isolated_fiber_flags` takes a fiber whose skeleton pixels reach the
outermost row or column as continuing outside the scan, with no margin. The
frame was widened to a margin of 1<!--n:value tried--> to 5<!--n:value tried--> px on the traced fibers of each test
input (experiment frame_margin):

| Input | Fibers | Reaching the frame, no margin | 2<!--n:value tried--> px margin | 5<!--n:value tried--> px margin |
|---|---|---|---|---|
| tunicate CNF | 63<!--m:frame_margin.tunicate.fibers--> | 17<!--m:frame_margin.tunicate.margin_0.reaching--> | 17<!--m:frame_margin.tunicate.margin_2.reaching--> | 17<!--m:frame_margin.tunicate.margin_5.reaching--> |
| higher-plant TOC | 15<!--m:frame_margin.hplantTOC.fibers--> | 3<!--m:frame_margin.hplantTOC.margin_0.reaching--> | 3<!--m:frame_margin.hplantTOC.margin_2.reaching--> | 3<!--m:frame_margin.hplantTOC.margin_5.reaching--> |
| Bruker NDTOC | 142<!--m:frame_margin.NDTOC.fibers--> | 16<!--m:frame_margin.NDTOC.margin_0.reaching--> | 16<!--m:frame_margin.NDTOC.margin_2.reaching--> | 17<!--m:frame_margin.NDTOC.margin_5.reaching--> |

Margins of 1<!--n:value tried--> and 2<!--n:value tried--> px changed no verdict (changes: 0<!--m:frame_margin.all.changed_up_to_2-->). From 3<!--n:value tried--> px on,
1<!--m:frame_margin.all.changed_at_5--> fiber of the Bruker scan joins. Rendered over the calibrated height
image, it is a short fragment between crossings that runs along the left border
a few pixels from it rather than out of the scan, so a margin would count it as
continuing outside the scan when it does not.

### 6.2 Length bias of the isolated population

"Exclude non-isolated" keeps the fibers that touch no other fiber and stay
inside the scan. Whether that population is a fair sample of fiber lengths was
checked on straight segments placed at random in a unit square (experiment
isolation_length_bias): lengths drawn from a log-normal distribution of median
0.08<!--c:scripts/measure_docs.py::ISOLATION_MEDIAN_LENGTH--> and log-sigma 0.6<!--c:scripts/measure_docs.py::ISOLATION_LOG_SIGMA-->, uniformly random centres and angles, 200<!--c:scripts/measure_docs.py::ISOLATION_SCENES--> scenes
per count. A segment counts as isolated when it crosses no other segment and lies
wholly inside the square.

| Segments per scene | Isolated (%) | Median length, all | Median length, isolated | Isolated shorter by (%) |
|---|---|---|---|---|
| 20<!--n:value tried--> | 79<!--m:isolation_length_bias.n20.isolated_share_percent--> | 0.081<!--m:isolation_length_bias.n20.all_median--> | 0.074<!--m:isolation_length_bias.n20.isolated_median--> | 9<!--m:isolation_length_bias.n20.shorter_percent--> |
| 60<!--n:value tried--> | 65<!--m:isolation_length_bias.n60.isolated_share_percent--> | 0.080<!--m:isolation_length_bias.n60.all_median--> | 0.070<!--m:isolation_length_bias.n60.isolated_median--> | 13<!--m:isolation_length_bias.n60.shorter_percent--> |
| 150<!--n:value tried--> | 44<!--m:isolation_length_bias.n150.isolated_share_percent--> | 0.080<!--m:isolation_length_bias.n150.all_median--> | 0.062<!--m:isolation_length_bias.n150.isolated_median--> | 23<!--m:isolation_length_bias.n150.shorter_percent--> |

The isolated segments were shorter than the whole population at every density,
and the more so the denser the scene. The isolated population therefore under-represents
long fibers; it measures whole fibers, but not the lengths of a fair sample of
them.

### 6.3 The Kaplan–Meier length estimate

GUI03's `Kaplan-Meier` frame mode (`measure.kaplan_meier_length_weights`) uses
every fiber with an end of its own: one with both ends its own is a length seen
whole, one with a single end of its own is known only to be at least as long as
measured (censored), and one with none is not used. It was checked on straight
segments with the log-normal lengths of §6.2 placed at uniformly random centres
and angles over a region larger than the scan, so that the scan is a window on
an even dispersion (experiment kaplan_meier_length). Each segment was cut at the
scan border and at every crossing with another segment, except a share of the
crossings that fiber connection was taken to rejoin; 200<!--c:scripts/measure_docs.py::KAPLAN_MEIER_SCENES--> scenes per row. The
generating distribution has median 0.080<!--m:kaplan_meier_length.true.q50--> and 90<!--n:label-->th percentile 0.173<!--m:kaplan_meier_length.true.q90-->.

| Segments per unit area | Crossings rejoined (%) | Seen whole (%) | Median, all pieces | Median, seen whole | Median, Kaplan–Meier | 90<!--n:label-->th percentile, seen whole | 90<!--n:label-->th percentile, Kaplan–Meier |
|---|---|---|---|---|---|---|---|
| 20<!--n:value tried--> | 0<!--n:value tried--> | 64<!--m:kaplan_meier_length.d20.r0.whole_percent--> | 0.066<!--m:kaplan_meier_length.d20.r0.pieces.q50--> | 0.074<!--m:kaplan_meier_length.d20.r0.isolated.q50--> | 0.080<!--m:kaplan_meier_length.d20.r0.km.q50--> | 0.153<!--m:kaplan_meier_length.d20.r0.isolated.q90--> | 0.176<!--m:kaplan_meier_length.d20.r0.km.q90--> |
| 20<!--n:value tried--> | 90<!--n:value tried--> | 79<!--m:kaplan_meier_length.d20.r90.whole_percent--> | 0.073<!--m:kaplan_meier_length.d20.r90.pieces.q50--> | 0.077<!--m:kaplan_meier_length.d20.r90.isolated.q50--> | 0.080<!--m:kaplan_meier_length.d20.r90.km.q50--> | 0.158<!--m:kaplan_meier_length.d20.r90.isolated.q90--> | 0.170<!--m:kaplan_meier_length.d20.r90.km.q90--> |
| 60<!--n:value tried--> | 0<!--n:value tried--> | 43<!--m:kaplan_meier_length.d60.r0.whole_percent--> | 0.054<!--m:kaplan_meier_length.d60.r0.pieces.q50--> | 0.069<!--m:kaplan_meier_length.d60.r0.isolated.q50--> | 0.079<!--m:kaplan_meier_length.d60.r0.km.q50--> | 0.140<!--m:kaplan_meier_length.d60.r0.isolated.q90--> | 0.170<!--m:kaplan_meier_length.d60.r0.km.q90--> |
| 60<!--n:value tried--> | 90<!--n:value tried--> | 78<!--m:kaplan_meier_length.d60.r90.whole_percent--> | 0.072<!--m:kaplan_meier_length.d60.r90.pieces.q50--> | 0.076<!--m:kaplan_meier_length.d60.r90.isolated.q50--> | 0.080<!--m:kaplan_meier_length.d60.r90.km.q50--> | 0.161<!--m:kaplan_meier_length.d60.r90.isolated.q90--> | 0.173<!--m:kaplan_meier_length.d60.r90.km.q90--> |
| 150<!--n:value tried--> | 0<!--n:value tried--> | 21<!--m:kaplan_meier_length.d150.r0.whole_percent--> | 0.038<!--m:kaplan_meier_length.d150.r0.pieces.q50--> | 0.062<!--m:kaplan_meier_length.d150.r0.isolated.q50--> | 0.080<!--m:kaplan_meier_length.d150.r0.km.q50--> | 0.120<!--m:kaplan_meier_length.d150.r0.isolated.q90--> | 0.173<!--m:kaplan_meier_length.d150.r0.km.q90--> |
| 150<!--n:value tried--> | 90<!--n:value tried--> | 77<!--m:kaplan_meier_length.d150.r90.whole_percent--> | 0.071<!--m:kaplan_meier_length.d150.r90.pieces.q50--> | 0.076<!--m:kaplan_meier_length.d150.r90.isolated.q50--> | 0.080<!--m:kaplan_meier_length.d150.r90.km.q50--> | 0.161<!--m:kaplan_meier_length.d150.r90.isolated.q90--> | 0.173<!--m:kaplan_meier_length.d150.r90.km.q90--> |

Over the quartiles and the 90<!--n:label-->th percentile of every row, the Kaplan–Meier
estimate lay within −1.4–1.9<!--m:kaplan_meier_length.km.error_range_percent--> % of the generating distribution, and the
pieces seen whole within −30–−3.2<!--m:kaplan_meier_length.isolated.error_range_percent--> %. At most 0.41<!--m:kaplan_meier_length.d150.r0.unassigned_percent--> % of the
estimated distribution lay beyond the longest piece seen whole, where it cannot
be placed. The segments are straight, every crossing is found, and no piece is
lost for being short. The estimate also assumes that where a fiber is cut does
not depend on its length; here the crossings fall at random along each
segment.

## 7. Ground-truth benchmark on synthetic scans

`scripts/ground_truth_benchmark.py` draws scans whose fibers have known
heights, lengths, apparent widths and kinks, analyzes them with the default
settings and scores the fragments the analysis reports against the truth
(experiment ground_truth_benchmark). Its design, given in the script's
docstring, was committed before its main, sweep and control sets were run; the
two changes made after the first run are listed in §7.1. No pass or fail
criterion is set: the result is the accuracy below and the conditions over
which it holds.

### 7.1 Design

Three conditions follow the three bundled scans. Each takes from one scan its
scan size, fiber height range, fiber length per area, round particles and
glitch bands (experiment bundled_scene_stats) and its background: white noise,
scan-line offsets, tilt, bowl, and a roughness amplitude chosen so that the
default analysis leaves the scan's spread after calibration (experiment
synthetic_background_match). Every scene is 1024<!--c:scripts/ground_truth_benchmark.py::FIELD_PX--> px square. With
probability 0.5<!--c:scripts/ground_truth_benchmark.py::P_KINKED--> a fiber is kinked, straight between kinks whose interior
angles are uniform over 60–175<!--c:scripts/ground_truth_benchmark.py::KINK_INTERIOR_RANGE_DEG-->°; otherwise it is smooth, made of straight and
gently curved stretches with no kink. Its thickness is uniform between the
10<!--n:label-->th and 90<!--n:label-->th percentiles of the median heights of the fragments the
default analysis keeps on the scan, its length log-uniform from 100<!--c:scripts/ground_truth_benchmark.py::FIBER_LENGTH_MIN_NM--> nm to
the scan width, and its start and direction random, so fibers cross one
another and leave the frame.

The probe is the nominal tip of the laboratory's cantilever, an Olympus
OMCL-AC240TS-C3: radius 7<!--c:scripts/ground_truth_benchmark.py::NOMINAL_TIP_RADIUS_NM--> nm and half angle 17.5<!--c:scripts/ground_truth_benchmark.py::TIP_HALF_ANGLE_DEG-->°. The fiber section is
taken from the literature, not fitted to the scans. For the higher-plant and
NDTOC conditions it is a rectangle lying on its wide face, 1.3<!--n:design value--> times as wide
as it is thick, the middle of the width-to-thickness ratios that Jiang et
al. (2013<!--n:citation-->, *RSC Adv.* 3<!--n:citation-->(30<!--n:citation-->), 12366–12375<!--n:citation-->) report for TEMPO-oxidized
rice-straw nanofibrils as TEM width over AFM thickness, 1.24<!--n:citation--> to 1.38<!--n:citation-->. For the
tunicate condition it is a parallelogram 2<!--n:design value--> times as wide as it is thick
with its sides at 60<!--n:design value-->° to the base; no source was found for these two
numbers. The fibers so drawn are narrower in the image than the
scans' fibers (§7.2), and the section and tip-radius sweeps (§7.6) show
where the scans' width falls; nothing was tuned to reach it.

A fragment belongs to the fiber whose centerline its own follows at a median
distance within 0.5<!--c:scripts/ground_truth_benchmark.py::MATCH_TOL_W--> of that fiber's apparent width (at least 2<!--c:scripts/ground_truth_benchmark.py::MATCH_TOL_MIN_PX--> px); one that
belongs to none is a false fragment. A point of a fiber is covered when a
fragment of that fiber passes within the same distance. A fragment's height is
compared with the section's height, and its apparent width with the full width
at half maximum of the drawn section under the probe. A fiber is cut into
pieces at the frame and in its contact zones: where another fiber's
centerline, or its own further along, comes closer than the sum of the two
fibers' apparent widths. When a fragment covers one piece, over at least
one width or a fifth of its length, covers no other piece, and no other
fragment covers that piece so, its length is compared with the piece's. A
truth kink is found when a kink of a fragment of its fiber lies within
1<!--c:scripts/ground_truth_benchmark.py::KINK_TOL_W--> apparent width of it, one to one. A truth kink within a width of a contact
zone, or on no fragment, is counted apart, and a detected kink near such a
kink or a contact zone is counted as at a contact, not as false. The main table uses 20<!--m:ground_truth_benchmark.main.hplantTOC.scenes--> seeds per condition; each level of
the one-factor sweeps, run on the higher-plant condition, and each negative
control uses 5<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.scenes-->. Before any statement on this page about what was
detected was written, the overlay of truth and fragments was viewed for the
first seed of every condition and for both extreme levels of every sweep.

Two changes were made after the first run, and the script's docstring records
them. The fiber-free controls failed because the scene renderer requires a
centerline; they now receive one lying outside the image, which draws nothing.
And each score now also lists, per fiber, its thickness and how many of its
points a fragment covers; this was added after the first results showed whole
fibers missing, to give the thickness table of §7.3.

### 7.2 Accuracy at the conditions of the bundled scans

Medians, with the quartiles in parentheses:

| | higher-plant TOC | tunicate CNF | Bruker NDTOC |
|---|---|---|---|
| Scenes | 20<!--m:ground_truth_benchmark.main.hplantTOC.scenes--> | 20<!--m:ground_truth_benchmark.main.tunicate.scenes--> | 20<!--m:ground_truth_benchmark.main.NDTOC.scenes--> |
| Truth length covered by a fragment | 0.79<!--m:ground_truth_benchmark.main.hplantTOC.covered_fraction--> | 0.95<!--m:ground_truth_benchmark.main.tunicate.covered_fraction--> | 0.86<!--m:ground_truth_benchmark.main.NDTOC.covered_fraction--> |
| Fragment length lying on a truth fiber | 0.943<!--m:ground_truth_benchmark.main.hplantTOC.on_truth_fraction--> | 0.999<!--m:ground_truth_benchmark.main.tunicate.on_truth_fraction--> | 1.000<!--m:ground_truth_benchmark.main.NDTOC.on_truth_fraction--> |
| Apparent width of the fragments, median (px) | 4.25<!--m:ground_truth_benchmark.main.hplantTOC.fragment_width_px.median--> | 5.00<!--m:ground_truth_benchmark.main.tunicate.fragment_width_px.median--> | 4.75<!--m:ground_truth_benchmark.main.NDTOC.fragment_width_px.median--> |
| Apparent width of the scan's fibers, median (px) | 7.625<!--m:bundled_scene_stats.hplantTOC.width.analysis_px--> | 8.000<!--m:bundled_scene_stats.tunicate.width.analysis_px--> | 8.625<!--m:bundled_scene_stats.NDTOC.width.analysis_px--> |
| Height error (nm) | +0.018<!--m:ground_truth_benchmark.main.hplantTOC.height_error_nm.median--> (−0.000<!--m:ground_truth_benchmark.main.hplantTOC.height_error_nm.q25--> to +0.034<!--m:ground_truth_benchmark.main.hplantTOC.height_error_nm.q75-->) | +0.027<!--m:ground_truth_benchmark.main.tunicate.height_error_nm.median--> (+0.007<!--m:ground_truth_benchmark.main.tunicate.height_error_nm.q25--> to +0.050<!--m:ground_truth_benchmark.main.tunicate.height_error_nm.q75-->) | +0.044<!--m:ground_truth_benchmark.main.NDTOC.height_error_nm.median--> (−0.006<!--m:ground_truth_benchmark.main.NDTOC.height_error_nm.q25--> to +0.090<!--m:ground_truth_benchmark.main.NDTOC.height_error_nm.q75-->) |
| Relative height error | +0.010<!--m:ground_truth_benchmark.main.hplantTOC.height_error_rel.median--> | +0.004<!--m:ground_truth_benchmark.main.tunicate.height_error_rel.median--> | +0.023<!--m:ground_truth_benchmark.main.NDTOC.height_error_rel.median--> |
| Apparent-width error (nm) | −0.63<!--m:ground_truth_benchmark.main.hplantTOC.width_error_nm.median--> (−0.75<!--m:ground_truth_benchmark.main.hplantTOC.width_error_nm.q25--> to −0.52<!--m:ground_truth_benchmark.main.hplantTOC.width_error_nm.q75-->) | −1.69<!--m:ground_truth_benchmark.main.tunicate.width_error_nm.median--> (−1.96<!--m:ground_truth_benchmark.main.tunicate.width_error_nm.q25--> to −1.32<!--m:ground_truth_benchmark.main.tunicate.width_error_nm.q75-->) | −0.45<!--m:ground_truth_benchmark.main.NDTOC.width_error_nm.median--> (−0.62<!--m:ground_truth_benchmark.main.NDTOC.width_error_nm.q25--> to −0.29<!--m:ground_truth_benchmark.main.NDTOC.width_error_nm.q75-->) |
| Length error, both ends the fiber's own (nm) | +0.7<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.end+end.median--> (−0.7<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.end+end.q25--> to +1.8<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.end+end.q75-->) | +1.0<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.end+end.median--> (−2.2<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.end+end.q25--> to +4.3<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.end+end.q75-->) | +0.5<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.end+end.median--> (−0.4<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.end+end.q25--> to +1.7<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.end+end.q75-->) |
| Length error, one own end and the frame (nm) | −0.2<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.end+frame.median--> (−1.8<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.end+frame.q25--> to +0.9<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.end+frame.q75-->) | −1.6<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.end+frame.median--> (−7.3<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.end+frame.q25--> to +3.0<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.end+frame.q75-->) | +0.2<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.end+frame.median--> (−1.7<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.end+frame.q25--> to +1.7<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.end+frame.q75-->) |
| Length error, one own end and a contact (nm) | +15.3<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.contact+end.median--> (+12.7<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.contact+end.q25--> to +17.2<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.contact+end.q75-->) | +42.2<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.contact+end.median--> (+33.8<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.contact+end.q25--> to +54.0<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.contact+end.q75-->) | +15.9<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.contact+end.median--> (+12.7<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.contact+end.q25--> to +19.9<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.contact+end.q75-->) |
| Length error, contacts at both ends (nm) | +31.2<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.contact+contact.median--> (+27.2<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.contact+contact.q25--> to +35.9<!--m:ground_truth_benchmark.main.hplantTOC.length_error_nm.contact+contact.q75-->) | +86.6<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.contact+contact.median--> (+73.0<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.contact+contact.q25--> to +109.7<!--m:ground_truth_benchmark.main.tunicate.length_error_nm.contact+contact.q75-->) | +30.6<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.contact+contact.median--> (+24.8<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.contact+contact.q25--> to +37.2<!--m:ground_truth_benchmark.main.NDTOC.length_error_nm.contact+contact.q75-->) |
| Kinks of interior angle under 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->° found | 29<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.below_150[0]--> of 32<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.below_150[1]--> | 253<!--m:ground_truth_benchmark.main.tunicate.kink_recall.below_150[0]--> of 257<!--m:ground_truth_benchmark.main.tunicate.kink_recall.below_150[1]--> | 116<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.below_150[0]--> of 119<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.below_150[1]--> |
| Kinks of 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->° to 175<!--n:bin edge-->° found | 0<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.above_150[0]--> of 10<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.above_150[1]--> | 6<!--m:ground_truth_benchmark.main.tunicate.kink_recall.above_150[0]--> of 86<!--m:ground_truth_benchmark.main.tunicate.kink_recall.above_150[1]--> | 0<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.above_150[0]--> of 43<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.above_150[1]--> |
| Kink-angle error (°) | +2.1<!--m:ground_truth_benchmark.main.hplantTOC.kink_angle_error_deg.median--> (+1.3<!--m:ground_truth_benchmark.main.hplantTOC.kink_angle_error_deg.q25--> to +3.7<!--m:ground_truth_benchmark.main.hplantTOC.kink_angle_error_deg.q75-->) | +2.3<!--m:ground_truth_benchmark.main.tunicate.kink_angle_error_deg.median--> (+0.9<!--m:ground_truth_benchmark.main.tunicate.kink_angle_error_deg.q25--> to +3.9<!--m:ground_truth_benchmark.main.tunicate.kink_angle_error_deg.q75-->) | +2.0<!--m:ground_truth_benchmark.main.NDTOC.kink_angle_error_deg.median--> (+0.5<!--m:ground_truth_benchmark.main.NDTOC.kink_angle_error_deg.q25--> to +3.7<!--m:ground_truth_benchmark.main.NDTOC.kink_angle_error_deg.q75-->) |
| False kinks per µm, kinked fibers | 0.14<!--m:ground_truth_benchmark.main.hplantTOC.false_kinks_per_um.kinked--> | 0.01<!--m:ground_truth_benchmark.main.tunicate.false_kinks_per_um.kinked--> | 0.07<!--m:ground_truth_benchmark.main.NDTOC.false_kinks_per_um.kinked--> |
| False kinks per µm, smooth fibers | 0.17<!--m:ground_truth_benchmark.main.hplantTOC.false_kinks_per_um.smooth--> | 0.01<!--m:ground_truth_benchmark.main.tunicate.false_kinks_per_um.smooth--> | 0.04<!--m:ground_truth_benchmark.main.NDTOC.false_kinks_per_um.smooth--> |
| False fragments per µm<!--n:unit-->², on a particle | 0.16<!--m:ground_truth_benchmark.main.hplantTOC.false_fragments_per_um2.on_particle--> | 0.00<!--m:ground_truth_benchmark.main.tunicate.false_fragments_per_um2.on_particle--> | 0.01<!--m:ground_truth_benchmark.main.NDTOC.false_fragments_per_um2.on_particle--> |
| False fragments per µm<!--n:unit-->², elsewhere | 0.75<!--m:ground_truth_benchmark.main.hplantTOC.false_fragments_per_um2.elsewhere--> | 0.00<!--m:ground_truth_benchmark.main.tunicate.false_fragments_per_um2.elsewhere--> | 0.00<!--m:ground_truth_benchmark.main.NDTOC.false_fragments_per_um2.elsewhere--> |

The errors are those of the matched fragments. Fibers that the analysis does
not report at all are not in them; they lower the covered length and are
discussed in §7.3. The fragments' apparent width is narrower than the drawn
section's full width at half maximum, by the width error above, and the drawn
fibers are narrower than the scans' fibers. A piece bounded by a contact zone
is compared with a truth piece that ends at the edge of that zone, as defined
in §7.1, so its length error is not the error of a fiber measured between its
own ends; those are the rows with both ends the fiber's own or one at the
frame.

### 7.3 Fibers lost whole

On the overlays, some fibers that stand out clearly in the calibrated image
carry no fragment. Two of them, on the first seed of the higher-plant and
NDTOC conditions, were followed through the steps of binarization
(`Segmenter.__call__`), counting the pixels within 2<!--c:scripts/measure_docs.py::GT_TRACE_RADIUS_PX--> px of the fiber's
centerline outside its contact zones:

| | higher-plant TOC, seed 0<!--n:label-->, fiber 4<!--n:label--> | Bruker NDTOC, seed 0<!--n:label-->, fiber 18<!--n:label--> |
|---|---|---|
| Thickness drawn, median (nm) | 1.27<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.thickness_nm--> | 0.89<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.thickness_nm--> |
| Largest height in the image the height filter reads (nm) | 1.49<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.max_height_nm--> | 1.42<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.max_height_nm--> |
| `low_threshold` (nm) | 1.8<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.low_threshold_nm--> | 1.8<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.low_threshold_nm--> |
| Pixels above the thresholds (`binary_image`) | 813<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.pixels.binary_image--> | 882<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.pixels.binary_image--> |
| after small components are removed and a 3<!--n:label-->×3<!--n:label--> median applied (`no_small_binary_image`) | 813<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.pixels.no_small_binary_image--> | 887<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.pixels.no_small_binary_image--> |
| after the linearity filter (`no_linear_binary_image`) | 813<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.pixels.no_linear_binary_image--> | 887<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.pixels.no_linear_binary_image--> |
| after the height filter (`no_low_binary_image`) | 0<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.pixels.no_low_binary_image--> | 0<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.pixels.no_low_binary_image--> |
| recovered as missed ridges (`ridge_recovered_image`) | 0<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.pixels.ridge_recovered_image--> | 0<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.pixels.ridge_recovered_image--> |
| in the binarized image (`binarized`) | 0<!--m:ground_truth_benchmark.traced.hplantTOC_s0.fiber4.pixels.binarized--> | 0<!--m:ground_truth_benchmark.traced.NDTOC_s0.fiber18.pixels.binarized--> |

Both fibers pass the thresholds, the removal of small components and the
linearity filter, and are removed whole by the height filter of §2.7: the
largest height along each stays below `low_threshold` = 1.8<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.low_threshold--> nm. Over the
main set, the share of the truth length a fragment covers, by fiber thickness:

| Thickness (nm) | higher-plant TOC | tunicate CNF | Bruker NDTOC |
|---|---|---|---|
| 0<!--n:bin edge-->–1.4<!--n:bin edge--> | 0.27<!--m:ground_truth_benchmark.main.hplantTOC.covered_by_thickness.0-1.4--> | — | 0.64<!--m:ground_truth_benchmark.main.NDTOC.covered_by_thickness.0-1.4--> |
| 1.4<!--n:bin edge-->–1.6<!--n:bin edge--> | 0.68<!--m:ground_truth_benchmark.main.hplantTOC.covered_by_thickness.1.4-1.6--> | — | 0.96<!--m:ground_truth_benchmark.main.NDTOC.covered_by_thickness.1.4-1.6--> |
| 1.6<!--n:bin edge-->–1.8<!--n:bin edge--> | 0.98<!--m:ground_truth_benchmark.main.hplantTOC.covered_by_thickness.1.6-1.8--> | — | 0.96<!--m:ground_truth_benchmark.main.NDTOC.covered_by_thickness.1.6-1.8--> |
| 1.8<!--n:bin edge-->–2<!--n:bin edge--> | 0.98<!--m:ground_truth_benchmark.main.hplantTOC.covered_by_thickness.1.8-2--> | — | 0.96<!--m:ground_truth_benchmark.main.NDTOC.covered_by_thickness.1.8-2--> |
| 2<!--n:bin edge-->–2.4<!--n:bin edge--> | 0.99<!--m:ground_truth_benchmark.main.hplantTOC.covered_by_thickness.2-2.4--> | — | 0.95<!--m:ground_truth_benchmark.main.NDTOC.covered_by_thickness.2-2.4--> |
| 2.4<!--n:bin edge-->–3<!--n:bin edge--> | — | — | 0.97<!--m:ground_truth_benchmark.main.NDTOC.covered_by_thickness.2.4-3--> |
| 3<!--n:bin edge-->–5<!--n:bin edge--> | — | 0.93<!--m:ground_truth_benchmark.main.tunicate.covered_by_thickness.3-5--> | — |
| 5<!--n:bin edge-->–8<!--n:bin edge--> | — | 0.95<!--m:ground_truth_benchmark.main.tunicate.covered_by_thickness.5-8--> | — |
| 8<!--n:bin edge-->–11<!--n:bin edge--> | — | 0.96<!--m:ground_truth_benchmark.main.tunicate.covered_by_thickness.8-11--> | — |

The thinner the fiber, the less of it the analysis reports. The thicknesses
of each condition come from the fragments the default analysis kept on the
bundled scan (§7.1), so they already lack the fibers this filter removed
there, and these shares do not estimate how much of a real scan is lost. What
the filter removes on the bundled scans is described in §2.7. The covered length also rose with the white noise, from
0.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.covered_fraction--> at half the condition's noise to 0.97<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.covered_fraction--> at four times it (§7.6).

### 7.4 False fragments

The negative controls are the conditions' scenes with no fiber, with and
without their particles, rendered on 5<!--m:ground_truth_benchmark.controls.hplantTOC_background_only.scenes--> seeds each:

| Condition | Control | False fragments per µm<!--n:unit-->², on a particle | elsewhere |
|---|---|---|---|
| higher-plant TOC | `background_only` | 0.00<!--m:ground_truth_benchmark.controls.hplantTOC_background_only.false_fragments_per_um2.on_particle--> | 0.65<!--m:ground_truth_benchmark.controls.hplantTOC_background_only.false_fragments_per_um2.elsewhere--> |
| higher-plant TOC | `background_particles` | 0.10<!--m:ground_truth_benchmark.controls.hplantTOC_background_particles.false_fragments_per_um2.on_particle--> | 0.60<!--m:ground_truth_benchmark.controls.hplantTOC_background_particles.false_fragments_per_um2.elsewhere--> |
| tunicate CNF | `background_only` | 0.00<!--m:ground_truth_benchmark.controls.tunicate_background_only.false_fragments_per_um2.on_particle--> | 0.00<!--m:ground_truth_benchmark.controls.tunicate_background_only.false_fragments_per_um2.elsewhere--> |
| tunicate CNF | `background_particles` | 0.00<!--m:ground_truth_benchmark.controls.tunicate_background_particles.false_fragments_per_um2.on_particle--> | 0.00<!--m:ground_truth_benchmark.controls.tunicate_background_particles.false_fragments_per_um2.elsewhere--> |
| Bruker NDTOC | `background_only` | 0.00<!--m:ground_truth_benchmark.controls.NDTOC_background_only.false_fragments_per_um2.on_particle--> | 0.00<!--m:ground_truth_benchmark.controls.NDTOC_background_only.false_fragments_per_um2.elsewhere--> |
| Bruker NDTOC | `background_particles` | 0.00<!--m:ground_truth_benchmark.controls.NDTOC_background_particles.false_fragments_per_um2.on_particle--> | 0.00<!--m:ground_truth_benchmark.controls.NDTOC_background_particles.false_fragments_per_um2.elsewhere--> |

Of the three scans only the higher-plant one has a band of displaced scan
lines, and its condition draws one. On the overlays the false fragments of
the higher-plant scenes lie along that band, and the glitch sweep (§7.6) gave
0.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.false_fragments_per_um2.elsewhere--> false fragments per µm<!--n:unit-->² away from particles with no band,
0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.false_fragments_per_um2.elsewhere--> with one and 2.96<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.false_fragments_per_um2.elsewhere--> with four. On particles, the higher-plant scenes gave
0.16<!--m:ground_truth_benchmark.main.hplantTOC.false_fragments_per_um2.on_particle--> per µm<!--n:unit-->², and 0.60<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.false_fragments_per_um2.on_particle--> with three times the condition's particles.

### 7.5 Kinks

Truth kinks found, by interior angle, over the main set:

| Interior angle (°) | higher-plant TOC | tunicate CNF | Bruker NDTOC |
|---|---|---|---|
| 60<!--n:bin edge-->–90<!--n:bin edge--> | 7<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.60-90[0]--> of 7<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.60-90[1]--> | 73<!--m:ground_truth_benchmark.main.tunicate.kink_recall.60-90[0]--> of 73<!--m:ground_truth_benchmark.main.tunicate.kink_recall.60-90[1]--> | 34<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.60-90[0]--> of 34<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.60-90[1]--> |
| 90<!--n:bin edge-->–120<!--n:bin edge--> | 13<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.90-120[0]--> of 14<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.90-120[1]--> | 100<!--m:ground_truth_benchmark.main.tunicate.kink_recall.90-120[0]--> of 100<!--m:ground_truth_benchmark.main.tunicate.kink_recall.90-120[1]--> | 42<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.90-120[0]--> of 42<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.90-120[1]--> |
| 120<!--n:bin edge-->–135<!--n:bin edge--> | 5<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.120-135[0]--> of 6<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.120-135[1]--> | 43<!--m:ground_truth_benchmark.main.tunicate.kink_recall.120-135[0]--> of 44<!--m:ground_truth_benchmark.main.tunicate.kink_recall.120-135[1]--> | 18<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.120-135[0]--> of 19<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.120-135[1]--> |
| 135<!--n:bin edge-->–150<!--n:bin edge--> | 4<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.135-150[0]--> of 5<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.135-150[1]--> | 37<!--m:ground_truth_benchmark.main.tunicate.kink_recall.135-150[0]--> of 40<!--m:ground_truth_benchmark.main.tunicate.kink_recall.135-150[1]--> | 22<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.135-150[0]--> of 24<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.135-150[1]--> |
| 150<!--n:bin edge-->–165<!--n:bin edge--> | 0<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.150-165[0]--> of 6<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.150-165[1]--> | 6<!--m:ground_truth_benchmark.main.tunicate.kink_recall.150-165[0]--> of 47<!--m:ground_truth_benchmark.main.tunicate.kink_recall.150-165[1]--> | 0<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.150-165[0]--> of 21<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.150-165[1]--> |
| 165<!--n:bin edge-->–175<!--n:bin edge--> | 0<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.165-175[0]--> of 4<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.165-175[1]--> | 0<!--m:ground_truth_benchmark.main.tunicate.kink_recall.165-175[0]--> of 39<!--m:ground_truth_benchmark.main.tunicate.kink_recall.165-175[1]--> | 0<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.165-175[0]--> of 22<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.165-175[1]--> |

The kink rule calls a bend a kink only when its interior angle is below
`kinkangle_deg` = 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->° (§4.4). The truth kinks above it are listed as well; of
them, 6<!--m:ground_truth_benchmark.main.tunicate.kink_recall.above_150[0]--> of 86<!--m:ground_truth_benchmark.main.tunicate.kink_recall.above_150[1]--> were found on the tunicate scenes and 0<!--m:ground_truth_benchmark.main.hplantTOC.kink_recall.above_150[0]--> and 0<!--m:ground_truth_benchmark.main.NDTOC.kink_recall.above_150[0]--> on the
other two. Below it, the found kink's angle exceeded the
truth by a median of 2.0<!--m:ground_truth_benchmark.main.NDTOC.kink_angle_error_deg.median--> to 2.3<!--m:ground_truth_benchmark.main.tunicate.kink_angle_error_deg.median-->° over the three conditions: the analysis
reads a kink as slightly less bent than drawn. False kinks, away from contact
zones, numbered 0.008<!--m:ground_truth_benchmark.main.tunicate.false_kinks_per_um.smooth--> to 0.17<!--m:ground_truth_benchmark.main.hplantTOC.false_kinks_per_um.smooth--> per µm of fragment on smooth fibers.

### 7.6 Range of validity

One factor was changed at a time on the higher-plant condition, the others at
its own values (marked base); medians:

| Factor | Level | Covered | Fragment width (px) | Height error (nm) | Width error (nm) | Length error, own ends (nm) | Kinks under 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->° found | Kink-angle error (°) | False fragments per µm<!--n:unit-->², not on a particle |
|---|---|---|---|---|---|---|---|---|---|
| Section | `round` | 0.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.covered_fraction--> | 3.50<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.fragment_width_px.median--> | −0.019<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.height_error_nm.median--> | −0.49<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.width_error_nm.median--> | +0.9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.length_error_nm.end+end.median--> | 7<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.kink_recall.below_150[0]--> of 7<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.kink_recall.below_150[1]--> | +1.7<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.kink_angle_error_deg.median--> | 0.95<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-round.false_fragments_per_um2.elsewhere--> |
| Section | `rect1.3` (base) | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect1.3.false_fragments_per_um2.elsewhere--> |
| Section | `rect2` | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.covered_fraction--> | 5.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.fragment_width_px.median--> | +0.021<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.height_error_nm.median--> | −0.59<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.width_error_nm.median--> | +0.8<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.kink_recall.below_150[1]--> | +1.3<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.kink_angle_error_deg.median--> | 0.95<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect2.false_fragments_per_um2.elsewhere--> |
| Section | `rect4` | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.covered_fraction--> | 6.50<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.fragment_width_px.median--> | +0.034<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.height_error_nm.median--> | −0.67<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.width_error_nm.median--> | +0.1<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.length_error_nm.end+end.median--> | 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.kink_recall.below_150[0]--> of 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.kink_recall.below_150[1]--> | +1.9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.kink_angle_error_deg.median--> | 0.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect4.false_fragments_per_um2.elsewhere--> |
| Section | `rect6` | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.covered_fraction--> | 8.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.fragment_width_px.median--> | +0.039<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.height_error_nm.median--> | −0.73<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.width_error_nm.median--> | −0.7<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.length_error_nm.end+end.median--> | 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.kink_recall.below_150[0]--> of 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.kink_recall.below_150[1]--> | +1.1<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.kink_angle_error_deg.median--> | 0.85<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.false_fragments_per_um2.elsewhere--> |
| Section | `para2-60` | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.covered_fraction--> | 5.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.fragment_width_px.median--> | +0.021<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.height_error_nm.median--> | −0.58<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.width_error_nm.median--> | +1.5<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.kink_recall.below_150[1]--> | +1.0<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.kink_angle_error_deg.median--> | 0.95<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-60.false_fragments_per_um2.elsewhere--> |
| Section | `para2-75` | 0.78<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.covered_fraction--> | 5.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.fragment_width_px.median--> | +0.022<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.height_error_nm.median--> | −0.60<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.width_error_nm.median--> | +1.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.length_error_nm.end+end.median--> | 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.kink_recall.below_150[0]--> of 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.kink_recall.below_150[1]--> | +1.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.kink_angle_error_deg.median--> | 0.85<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-para2-75.false_fragments_per_um2.elsewhere--> |
| Section | `twist2-p150` | 0.99<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.covered_fraction--> | 4.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.fragment_width_px.median--> | −0.044<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.height_error_nm.median--> | −0.58<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.width_error_nm.median--> | +1.5<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.kink_recall.below_150[1]--> | +2.0<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.kink_angle_error_deg.median--> | 0.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p150.false_fragments_per_um2.elsewhere--> |
| Section | `twist2-p300` | 0.99<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.covered_fraction--> | 4.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.fragment_width_px.median--> | −0.027<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.height_error_nm.median--> | −0.55<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.width_error_nm.median--> | +0.9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.kink_recall.below_150[1]--> | +1.9<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.kink_angle_error_deg.median--> | 0.65<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.false_fragments_per_um2.elsewhere--> |
| Section | `twist2-p600` | 0.99<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.covered_fraction--> | 4.50<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.fragment_width_px.median--> | −0.035<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.height_error_nm.median--> | −0.55<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.width_error_nm.median--> | +1.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.kink_recall.below_150[1]--> | +1.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.kink_angle_error_deg.median--> | 1.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p600.false_fragments_per_um2.elsewhere--> |
| Tip radius (nm) | 4<!--n:sweep level--> | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.covered_fraction--> | 3.50<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.fragment_width_px.median--> | +0.009<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.height_error_nm.median--> | −0.64<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.width_error_nm.median--> | +0.7<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.kink_recall.below_150[1]--> | +2.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.kink_angle_error_deg.median--> | 0.85<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm4.false_fragments_per_um2.elsewhere--> |
| Tip radius (nm) | 7<!--n:sweep level--> (base) | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm7.false_fragments_per_um2.elsewhere--> |
| Tip radius (nm) | 10<!--n:sweep level--> | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.covered_fraction--> | 5.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.fragment_width_px.median--> | +0.019<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.height_error_nm.median--> | −0.58<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.width_error_nm.median--> | +0.0<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.kink_recall.below_150[1]--> | +0.9<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.kink_angle_error_deg.median--> | 0.85<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm10.false_fragments_per_um2.elsewhere--> |
| Tip radius (nm) | 20<!--n:sweep level--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.covered_fraction--> | 6.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.fragment_width_px.median--> | +0.021<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.height_error_nm.median--> | −0.51<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.width_error_nm.median--> | −1.1<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.length_error_nm.end+end.median--> | 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.kink_recall.below_150[0]--> of 9<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.kink_recall.below_150[1]--> | +1.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.kink_angle_error_deg.median--> | 1.10<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.false_fragments_per_um2.elsewhere--> |
| Tip radius (nm) | 40<!--n:sweep level--> | 0.81<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.covered_fraction--> | 9.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.fragment_width_px.median--> | +0.028<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.height_error_nm.median--> | −0.43<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.width_error_nm.median--> | +0.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.length_error_nm.end+end.median--> | 8<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.kink_recall.below_150[0]--> of 8<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.kink_recall.below_150[1]--> | +1.1<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.kink_angle_error_deg.median--> | 0.90<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.false_fragments_per_um2.elsewhere--> |
| Scan size (µm) | 1<!--n:sweep level--> | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.covered_fraction--> | 9.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.fragment_width_px.median--> | +0.028<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.height_error_nm.median--> | −0.26<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.width_error_nm.median--> | +0.5<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.length_error_nm.end+end.median--> | 2<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.kink_recall.below_150[0]--> of 2<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.kink_recall.below_150[1]--> | +1.0<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.kink_angle_error_deg.median--> | 2.40<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um1.false_fragments_per_um2.elsewhere--> |
| Scan size (µm) | 2<!--n:sweep level--> (base) | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um2.false_fragments_per_um2.elsewhere--> |
| Scan size (µm) | 4<!--n:sweep level--> | 0.86<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.covered_fraction--> | 2.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.fragment_width_px.median--> | −0.011<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.height_error_nm.median--> | −0.86<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.width_error_nm.median--> | −1.3<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.length_error_nm.end+end.median--> | 41<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.kink_recall.below_150[0]--> of 48<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.kink_recall.below_150[1]--> | +5.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.kink_angle_error_deg.median--> | 0.21<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.false_fragments_per_um2.elsewhere--> |
| Scan size (µm) | 8<!--n:sweep level--> | 0.19<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.covered_fraction--> | 2.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.fragment_width_px.median--> | −0.131<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.height_error_nm.median--> | +5.95<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.width_error_nm.median--> | −706.5<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.length_error_nm.end+end.median--> | 17<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.kink_recall.below_150[0]--> of 32<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.kink_recall.below_150[1]--> | +7.7<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.kink_angle_error_deg.median--> | 0.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.false_fragments_per_um2.elsewhere--> |
| White noise (× condition) | 0.5<!--n:sweep level--> | 0.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.fragment_width_px.median--> | +0.011<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.height_error_nm.median--> | −0.63<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.width_error_nm.median--> | −0.0<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.length_error_nm.end+end.median--> | 7<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.kink_recall.below_150[0]--> of 7<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.kink_recall.below_150[1]--> | +3.1<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.kink_angle_error_deg.median--> | 1.10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale0.5.false_fragments_per_um2.elsewhere--> |
| White noise (× condition) | 1<!--n:sweep level--> (base) | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale1.false_fragments_per_um2.elsewhere--> |
| White noise (× condition) | 2<!--n:sweep level--> | 0.83<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.fragment_width_px.median--> | +0.027<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.height_error_nm.median--> | −0.63<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.width_error_nm.median--> | −0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.kink_recall.below_150[1]--> | +1.8<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.kink_angle_error_deg.median--> | 0.70<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale2.false_fragments_per_um2.elsewhere--> |
| White noise (× condition) | 4<!--n:sweep level--> | 0.97<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.fragment_width_px.median--> | +0.062<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.height_error_nm.median--> | −0.61<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.width_error_nm.median--> | +1.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.kink_angle_error_deg.median--> | 1.10<!--m:ground_truth_benchmark.sweeps.hplantTOC_white_noise_scale4.false_fragments_per_um2.elsewhere--> |
| Roughness (× condition) | 0<!--n:sweep level--> | 0.65<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.covered_fraction--> | 4.50<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.fragment_width_px.median--> | +0.010<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.height_error_nm.median--> | −0.68<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.width_error_nm.median--> | −0.0<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.length_error_nm.end+end.median--> | 6<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.kink_recall.below_150[0]--> of 6<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.kink_recall.below_150[1]--> | +2.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.kink_angle_error_deg.median--> | 0.35<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale0.false_fragments_per_um2.elsewhere--> |
| Roughness (× condition) | 1<!--n:sweep level--> (base) | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale1.false_fragments_per_um2.elsewhere--> |
| Roughness (× condition) | 2<!--n:sweep level--> | 0.87<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.fragment_width_px.median--> | +0.025<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.height_error_nm.median--> | −0.55<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.width_error_nm.median--> | −0.1<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.kink_recall.below_150[1]--> | +2.9<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.kink_angle_error_deg.median--> | 1.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_roughness_scale2.false_fragments_per_um2.elsewhere--> |
| Bowl (× condition) | 0<!--n:sweep level--> | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.fragment_width_px.median--> | +0.012<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.width_error_nm.median--> | +0.3<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.kink_recall.below_150[1]--> | +2.5<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale0.false_fragments_per_um2.elsewhere--> |
| Bowl (× condition) | 1<!--n:sweep level--> (base) | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale1.false_fragments_per_um2.elsewhere--> |
| Bowl (× condition) | 4<!--n:sweep level--> | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.fragment_width_px.median--> | +0.012<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.height_error_nm.median--> | −0.63<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.kink_angle_error_deg.median--> | 0.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_bowl_scale4.false_fragments_per_um2.elsewhere--> |
| Fiber length per area (× condition) | 0.5<!--n:sweep level--> | 0.71<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.fragment_width_px.median--> | +0.014<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.height_error_nm.median--> | −0.61<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.width_error_nm.median--> | −0.3<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.length_error_nm.end+end.median--> | 5<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.kink_recall.below_150[0]--> of 5<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.kink_recall.below_150[1]--> | +2.9<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.kink_angle_error_deg.median--> | 0.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale0.5.false_fragments_per_um2.elsewhere--> |
| Fiber length per area (× condition) | 1<!--n:sweep level--> (base) | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale1.false_fragments_per_um2.elsewhere--> |
| Fiber length per area (× condition) | 2<!--n:sweep level--> | 0.83<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.fragment_width_px.median--> | +0.014<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.height_error_nm.median--> | −0.61<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.length_error_nm.end+end.median--> | 13<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.kink_recall.below_150[0]--> of 13<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.kink_recall.below_150[1]--> | +3.1<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.kink_angle_error_deg.median--> | 0.95<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale2.false_fragments_per_um2.elsewhere--> |
| Fiber length per area (× condition) | 4<!--n:sweep level--> | 0.88<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.fragment_width_px.median--> | +0.015<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.height_error_nm.median--> | −0.61<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.width_error_nm.median--> | −0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.length_error_nm.end+end.median--> | 25<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.kink_recall.below_150[0]--> of 25<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.kink_recall.below_150[1]--> | +3.5<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.kink_angle_error_deg.median--> | 1.55<!--m:ground_truth_benchmark.sweeps.hplantTOC_fiber_density_scale4.false_fragments_per_um2.elsewhere--> |
| Particles per area (× condition) | 0<!--n:sweep level--> | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.fragment_width_px.median--> | +0.015<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.kink_angle_error_deg.median--> | 0.85<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale0.false_fragments_per_um2.elsewhere--> |
| Particles per area (× condition) | 1<!--n:sweep level--> (base) | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale1.false_fragments_per_um2.elsewhere--> |
| Particles per area (× condition) | 3<!--n:sweep level--> | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.fragment_width_px.median--> | +0.012<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.kink_angle_error_deg.median--> | 0.45<!--m:ground_truth_benchmark.sweeps.hplantTOC_particle_density_scale3.false_fragments_per_um2.elsewhere--> |
| Glitch bands | 0<!--n:sweep level--> | 0.77<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.covered_fraction--> | 4.50<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.height_error_nm.median--> | −0.68<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.kink_angle_error_deg.median--> | 0.00<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands0.false_fragments_per_um2.elsewhere--> |
| Glitch bands | 1<!--n:sweep level--> (base) | 0.79<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.height_error_nm.median--> | −0.66<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.width_error_nm.median--> | +0.2<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.kink_angle_error_deg.median--> | 0.80<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands1.false_fragments_per_um2.elsewhere--> |
| Glitch bands | 4<!--n:sweep level--> | 0.87<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.covered_fraction--> | 4.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.fragment_width_px.median--> | +0.013<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.height_error_nm.median--> | −0.63<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.width_error_nm.median--> | −1.3<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.length_error_nm.end+end.median--> | 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.kink_recall.below_150[0]--> of 10<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.kink_recall.below_150[1]--> | +2.4<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.kink_angle_error_deg.median--> | 2.96<!--m:ground_truth_benchmark.sweeps.hplantTOC_glitch_bands4.false_fragments_per_um2.elsewhere--> |

- Among the section and tip-radius levels, the fragments' apparent width
  reached the higher-plant scan's (7.625<!--m:bundled_scene_stats.hplantTOC.width.analysis_px--> px) only with a section 6<!--n:sweep level--> times as
  wide as thick (8.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-rect6.fragment_width_px.median--> px) or a tip radius of 40<!--n:sweep level--> nm (9.25<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm40.fragment_width_px.median--> px); at
  20<!--n:sweep level--> nm it was 6.75<!--m:ground_truth_benchmark.sweeps.hplantTOC_tip_radius_nm20.fragment_width_px.median--> px. Over every section and tip
  radius tried, every kink of interior angle below 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->° that could be
  assessed was found.
- A twisted section 2<!--n:design value--> times as wide as thick, whose height along the fiber
  changes as it turns, raised the covered length to 0.99<!--m:ground_truth_benchmark.sweeps.hplantTOC_section-twist2-p300.covered_fraction--> at a half-turn
  length of 300<!--n:sweep level--> nm.
- At a 4<!--n:sweep level--> µm scan (pixel 3.9<!--x:4000 / 1024--> nm) 41<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.kink_recall.below_150[0]--> of 48<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.kink_recall.below_150[1]--> kinks below
  150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->° were found and the angle error rose to 5.6<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um4.kink_angle_error_deg.median-->°. At an 8<!--n:sweep level--> µm scan
  (pixel 7.8<!--x:8000 / 1024--> nm) a fragment covered 0.19<!--m:ground_truth_benchmark.sweeps.hplantTOC_scan_um8.covered_fraction--> of the truth length: these fibers
  are then beyond what the analysis resolves.

### 7.7 What the benchmark does not show

- The bundled scans' backgrounds hold faint short strands, small bumps, pits
  and streaks along the scan lines. The synthetic background is isotropic
  correlated roughness whose amplitude was set so that the analysis leaves the
  scan's spread after calibration; its texture is not the scans', and false
  detections on it do not stand for those on a real background.
- Particles are spheres; elongated particles and debris are not drawn.
- A fiber keeps one section along its whole length, untwisted except at the
  twisted levels of the section sweep, whose half-turn lengths have no source.
  It has no taper and is not a bundle of fibrils, and two crossing fibers do
  not deform: the image there is the higher of the two sections.
- No source was found for the tunicate section's proportions and angle
  (§7.1).
- The scene settings are what the analysis reports on the real scans, so they
  carry the analysis's own errors (§7.3).
