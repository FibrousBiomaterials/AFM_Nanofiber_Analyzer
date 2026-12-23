# Analysis algorithms

This page explains what the four preprocessing stages actually do, and where in
the source each step lives. It is written for people who need to justify a
number in a figure caption: which decisions the software made on their behalf,
on what evidence, and which parameter changes each decision.

On this page, **preprocessing** means everything from the AFM height image to
the extracted fibers and their judged kinks (sharp bends of a fiber).
**Measurement** — counting fiber lengths, heights and so on — is done separately
from the preprocessing results (§5).

The API reference (built by Sphinx from `docs/api.rst`) documents each function's contract. This page documents the
reasoning that connects them.

What the stages did on the bundled scans and on synthetic data, and which
results several defaults were chosen by, are collected in
[Evaluation on particular data](validation.md). This page states such a result
only where it is needed to explain why a step is there or what it misses,
briefly, and says where it comes from (the evaluation section, or the figure
that shows it).

## How to read the code references

This section is for readers who check this page against the source code. If you
do not read the code, skip to "Conventions used throughout".

Code is referenced **by symbol name**, never by line number, because line
numbers go stale on the first unrelated edit. A reference such as
`Segmenter._binaryzation` means the method of that name in `afm_nanofiber_analyzer/segmenter.py`;
`bg_calibrator.BG_METHOD_NAMES` means the module-level constant. Every symbol
named on this page is checked against the source by
`tests/test_algorithm_docs.py` on every run of the test suite, so a rename or
removal fails the build rather than silently leaving this page wrong.

Each computation is also shown **with the code that performs it**. Every code
block starts with a header naming where it comes from:

```text
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._binaryzation
```

That is the file and the function, method (`Class.method`), or module constant
the code belongs to; a header may list several symbols of one file, separated by
commas. A line holding only `...` marks omitted code, and comments, blank rows
and the method's indentation are left out. An excerpt taken from the middle of a
loop may keep its indentation from the function body, so that it reads as the
inside of the loop. A line starting with `#` inside an excerpt is not a comment
of the source but this document's explanation of the code below it, and it is
not compared with the code. Every excerpt is compared, line for
line, with the symbol it names (`scripts/doc_excerpts.py`, run by
`tests/test_algorithm_docs.py` and by the pre-commit hook, the check that runs
automatically just before a commit), and the English and
Japanese pages must quote identical code, so an excerpt cannot silently differ
from what the software runs.

The same test guards the reverse direction: it hashes the algorithm modules —
the four stages and `afm_nanofiber_analyzer/centerline.py`, which places the centerline kinks are
judged on — with comments and docstrings stripped, so any change to what the
code computes fails until the recorded hashes are refreshed. The test checks
only that the code matches the record; it cannot tell whether this page was
reread. Rereading and correcting the affected sections before refreshing the
record is required by the project's development rules (`AGENTS.md`).

## Conventions used throughout

| Quantity | Unit | Notes |
|---|---|---|
| Height | nanometres (nm) | The loader converts to nm. Height thresholds set in nm (`global_threshold` (§2.1), `low_threshold` (§2.5), `bp_height` (§3.3) and others) are values on the **background-corrected** image and assume that the substrate sits at 0<!--n:definition--> nm. Some conditions are set not in nm but as a ratio to a fiber height (§3.4, §3.6). |
| In-plane distance | pixels (px) within the stages, nm or µm in the measured results | The stages' settings and computations are deliberately in pixels; lengths are converted to nm with the pixel size (nm/px) at measurement (§5). There are two exceptions. Ridge recovery (recovering missed fibers, §2.6, off by default) takes its settings in nm. Centerline placement and kink judgement (§4.2, §4.3) stretch the Y coordinates by the ratio of the Y to the X pixel size before computing directions and distances, but keep lengths in numbers of X pixels ("Physical geometry" in §4.2). |
| Angles | radians inside kink detection, degrees in the parameter file | `pipeline.build_stages` converts `kinkangle_deg` to radians when it constructs `KinkDetector`. |
| Array indexing (for code readers) | `image[row, column]`, i.e. `[y, x]` | Several helpers return `np.where` output, where the first array is the row index. |

**The analysis image is one pixel smaller than the raw scan on each axis, and
its pixel indices are shifted by one.**

- **What happens**: background correction (§1) has three methods (`trendfill`,
  `tophat`, `spline1d`), and each subtracts the background from
  `original[1:, 1:]`, the raw scan with its first row and first column cut off.
  Every later stage works on that cropped array, so pixel $(r, c)$ of the
  analysis is pixel $(r+1, c+1)$ of the raw scan.
- **Why**: `trendfill` and `spline1d` find the fiber pixels from differences
  between neighbouring pixels (§1.3). Each difference is taken as "right (lower)
  pixel minus left (upper) pixel" and placed at the right (lower) pixel, so only
  the first row and column have no difference. `tophat` crops to the same shape
  so that the later stages receive the same array size.
- **What it affects**: point coordinates stored in the bundle (the `.b2z` file
  holding the analysis results; see "Parameters" below), such as kink positions,
  are coordinates of this cropped array. The per-fiber measurement CSV holds no
  pixel coordinates, and lengths take the pixel size from the raw scan's pixel
  count (the bundle image size plus 1<!--n:definition-->), so cutting off one row and one column
  does not affect a length (`measure.measure_bundle`).

**Parameters.** Every user-settable value below is a field of
`pipeline.ProcParams`, saved beside each bundle (the `.b2z` file holding the
analysis results) as `<input_stem>_param.json`, where `<input_stem>` is the input
file name without its extension. The same values are also written into the bundle itself as provenance (§4.5).
They are every setting a user can change, but reproducing an analysis also
needs the software version (§6), because internal constants such as the hook
apex angle (§3.6) are not fields and are fixed by the version. Values quoted
as "default" are the `ProcParams` defaults, which are what the GUI and CLI
start from — not the constructor defaults of the stage classes, which differ in
places and apply only when a class is built directly in a script (for example
`noise_detect_factor` is 2<!--c:afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator.__init__(noise_detect_factor)--> in `BGCalibrator` and `h_length` is 12<!--c:afm_nanofiber_analyzer/segmenter.py::Segmenter.__init__(h_length)--> in `Segmenter`).
Stages built by passing a `ProcParams` to `pipeline.build_stages` use the
defaults given on this page.

## The pipeline in one view

Preprocessing has four stages:

1. **Background correction** (§1): subtract the sample tilt and the scanner's
   bowing, so the substrate sits at 0<!--n:definition--> nm everywhere.
2. **Binarization** (§2): decide for every pixel whether it is fiber or not, and
   build a black-and-white image marking the fiber pixels, the **mask**.
3. **Skeletonization** (§3): thin the fibers of the mask to lines one pixel
   wide, the **skeleton**.
4. **Kink detection** (§4): find where a fiber bends sharply at one place, a
   **kink**.

```mermaid
---
config:
  flowchart:
    wrappingWidth: 600
---
flowchart TD
    txt["raw AFM text / CSV"] -->|"afm_io.load_afm_text()"| orig
    gwy["Gwyddion .gwy"] -->|"gwy_io.load_gwy_image()"| orig
    orig["height array (nm)<br>ProcessedImage.original_image"]
    orig --> bg["Stage 1: background correction (§1) — BGCalibrator<br>output: calibrated_image (height in nm, substrate at 0)"]
    bg --> seg["Stage 2: binarization (§2) — Segmenter<br>output: binarized_image (black-and-white fiber mask)"]
    seg --> sk["Stage 3: skeletonization (§3) — Skeletonizer<br>output: skeleton_image (1 px wide skeleton) and ep / bp"]
    sk --> kd["Stage 4: kink detection (§4) — KinkDetector<br>output: kink points and angles per skeleton component<br>(judged on its centerline, §4.2)"]
    kd --> save[".b2z bundle + _param.json"]
```

The arrows give the order of processing. The names after "output:" are the
attributes of `ProcessedImage` that each stage writes: `original_image` is the loaded height image,
`calibrated_image` the background-corrected height image, `binarized_image` the
mask and `skeleton_image` the skeleton. The "input" and "output" lines of the
sections below use these names. `detection_image`, not in the diagram, is
written by background correction together with `calibrated_image`, and is the
image whose heights binarization and skeletonization read (§1.4, Storing the result). `ep` is the map of endpoints (where a line ends)
and `bp` the map of branch points (where a line forks); see §3.8.

![What each stage writes, on part of a bundled scan](images/pipeline_overview.png)

Figure 1<!--n:label-->: part of the bundled tunicate scan
(`testdata/TunicateACTOCCNF.txt`), analyzed with the default settings, as each
stage writes it. The lines of each panel title after its name give the class of the
stage and the `ProcessedImage` attributes it writes (a: the range the analysis
uses; e: the centerline is placed by `centerline.place_centerline` and kept in
the fiber's xtrack and ytrack). As in GUI01, heights are drawn in the afmhot
colour map and the mask and the skeleton in black and white. a: the raw height,
with its first row and column cut off as
described above; the substrate is tilted. b: the height after background
correction (§1). c: the mask (§2), its fiber pixels in white. d: the skeleton
(§3), in white, with its endpoints (orange) and branch points (green). e: the
centerline of each fiber (§4.2), in purple, drawn over the skeleton, and the
kinks judged on it (§4.3), circled in red. f:
the dashed square of d and e enlarged. The centerline does not follow the
steps of the skeleton pixels, and it stops short of the crossing, where §4.1
cuts the skeleton apart. (Drawn by `scripts/make_doc_figures.py` from the
bundle the default analysis writes.)

`pipeline.process_file` runs exactly this sequence, and both GUI01 (the
preprocessing window) and `cli.py process` (the command-line preprocessing
command) call it, so the two entry points cannot diverge. The stage
objects are built once by `pipeline.build_stages`.

Each stage reads what the previous one wrote and fails loudly at the boundary
if it is missing — `Segmenter.__call__` raises if `calibrated_image` is `None`
rather than failing somewhere inside OpenCV.

---

## 1. Background correction

**Code:** `afm_nanofiber_analyzer/bg_calibrator.py` — `BGCalibrator.__call__`, dispatching to
`_call_trendfill`, `_call_tophat`, or `_call_spline1d`.
**Reads:** `original_image`. **Writes:** `calibrated_image`, `detection_image`.

The background can be estimated in three ways (`trendfill`, `tophat`, `spline1d`),
chosen with the parameter `bg_method` (default `trendfill`).
`BGCalibrator.__call__` itself only dispatches to the chosen method:

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator.__call__
# Call the method bg_method selects
if self.bg_method == 'tophat':
    # §1.5
    self._call_tophat(image)
elif self.bg_method == 'spline1d':
    # §1.6
    self._call_spline1d(image)
else:
    # The default method (§1.4)
    self._call_trendfill(image)
```

### 1.1 The problem being solved

A raw AFM scan is not a height map of the specimen sitting on a flat plane. It
can carry the sample tilt and the scanner's bowl distortion.

Two consequences follow, and they set the design of this whole stage:

1. Every later threshold is an **absolute height in nm** above the substrate
   (`global_threshold` and `low_threshold` of binarization, `bp_height` of
   skeletonization, and so on); binarization (§2.1), for example, takes pixels
   higher than `global_threshold` as fiber candidates. They are only
   meaningful if the substrate has been brought to 0<!--n:definition--> nm everywhere: on a tilted
   image the same threshold is too low where the substrate is high and too high
   where it is low.
2. Any error of a background estimate that cannot reproduce that tilt or
   distortion becomes an error of the calibrated height itself and enters the
   later threshold tests.

### 1.2 The flow shared by the three methods

The methods estimate the background in different ways, which §1.4–§1.6 explain
one method at a time. The steps around the estimate, however, are the same in all
three:

1. Fit the trend to the pixels taken as background, and subtract it from the
   image.
2. Estimate the background from what remains, in the method's own way.
3. Add the trend back to the estimate. This is the background. `trendfill` and
   `spline1d` first smooth the estimate along X; `tophat` does not (§1.5).
4. Subtract the background from the original image (`tophat` also subtracts the
   median of the whole image, §1.5) and store the result with
   `BGCalibrator._store`.

`trendfill` and `spline1d` build a background-correction mask, with the same
code, before these steps (§1.3) and fit the trend to the pixels outside it only; `tophat`
builds no mask and fits the trend to every pixel (§1.5). This section explains
only the ideas of the flow. The code that fits the trend and stores the result
is shown within §1.4, in the order the default method `trendfill` runs it, and
§1.5 and §1.6 refer back to it.

**Subtracting the trend and adding it back.** The trend is a smooth surface
describing the slow tilt and bowing of the whole image. The restored background
(trend included) is finally subtracted from the original image, so the tilt and
bowing are removed in the end as well. The trend is taken out first so that the
background estimate is not disturbed by the tilt. Each method estimates the
background differently: `trendfill` fills the fiber pixels with the values of
the surrounding background (the fill, §1.4), `tophat` traces the image from
below with a disk larger than the fibers (the opening, §1.5), and `spline1d`
fills the fiber pixels of each row or column from that row's (column's) background points
(§1.6).
Why the tilt gets in the way is explained in each of those sections. The
fitting is done by
`BGCalibrator._fit_trend_surface` (§1.4, Step 3<!--n:label-->).

**Savitzky–Golay smoothing.** The Savitzky–Golay filter (Savitzky and Golay,
1964<!--n:citation-->, *Anal. Chem.* 36<!--n:citation-->(8<!--n:citation-->), 1627–1639<!--n:citation-->; `scipy.signal.savgol_filter`) smooths data by fitting
a polynomial within a small window slid along it. `trendfill` and `spline1d`
smooth their estimated background with this filter; `tophat` does not (§1.5). The window is `savgol_window` pixels
wide (default 31<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_window-->; on an image 1024<!--n:example--> pixels square, about 3<!--x:31 / 1024 * 100--> % of its
width), and the polynomial fitted in the window has degree `savgol_polyorder`
(default 1<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_polyorder-->, a straight line). It runs along X (along the rows) only and does
not smooth between rows (along Y). In the code, `signal.savgol_filter` is called
with its default axis, the image's last axis, which runs along the rows.

It runs along X only so that each scan line (row) keeps its own level in the
background. The height of a row can be offset a little from its neighbours, by
drift during the scan and the like (see why §1.3 fits X and Y separately).
Smoothing within each row leaves that offset in the row's background level, so
it is subtracted with the background. Smoothing across rows would mix in the
neighbouring rows' levels, leave the offset out of the background, and show it
as horizontal stripes in the corrected image (compared with smoothing along
both axes in [Evaluation on particular data](validation.md) §1.6).

### 1.3 The background-correction mask — shared by `trendfill` and `spline1d`

`trendfill` (§1.4) and `spline1d` (§1.6) first find and mark the fiber pixels
and leave them out of the background candidates, before they estimate the
background. This marked image is called the **background-correction mask**
(`fiber_mask` in the code). It is not the mask built by binarization in §2: it
is used only to estimate the background. `tophat` (§1.5) builds no such mask.

The mask is built in two steps: Step 1<!--n:label--> finds the fiber pixels, and Step 2<!--n:label-->
cleans and dilates their marks. Both methods build it by calling the same
functions in the same order: Step 1<!--n:label--> is `_detect_fiber_mask`, Step 2<!--n:label--> the
first part of `_bg_generate`. `_bg_generate` goes on to the fill of `trendfill`
(§1.4, Step 3<!--n:label-->); of what it returns, `spline1d` uses only `bg_only`, the
image with the mask's pixels left empty, and fills the holes again in its own
way (§1.6). How each method makes these calls is in the first excerpt of §1.4
and of §1.6.

#### Step 1 — Find the fiber pixels from gradient statistics

`BGCalibrator._detect_fiber_mask` runs four helpers in sequence. Two of them,
`_bg_fit` and `_extract_fiber`, call a further function inside
(`_noise_range` and `_lined_up_marks`).

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._detect_fiber_mask
# Height differences of neighbouring pixels (along X and along Y)
self.dif_x, self.dif_y = self._difXY(original)
# Fit a Gaussian plus a line to the peak of their histograms
self.histx, self.histy, self.outx, self.outy = self._bg_fit(self.dif_x, self.dif_y)
# Turn the differences into ternary maps of rises, flats and falls, against the peak's width
self.tri_difx, self.tri_dify = self._dif_sep(self.dif_x, self.dif_y, self.outx, self.outy)
# Read the maps row by row and column by column, and mark the patterns a fiber crossing makes
self.tri_difx_fill, self.tri_dify_fill = self._extract_fiber(self.tri_difx, self.tri_dify)
```

The table lists, in the order they are called, what each function does, the
variables its results go into, and the panels of Figure 2<!--n:label--> that draw them. The
variables come in pairs, X (along the rows, named with `x`) and Y (along the
columns, named with `y`), both made by the same code. Figure 2<!--n:label--> draws the X
side; only f draws the Y side (g combines the two).

| Function | What it does | Result variables | Figure 2<!--n:label--> |
|---|---|---|---|
| `_difXY` | takes the height differences of neighbouring pixels | `dif_x`, `dif_y` | the x axis of b |
| `_bg_fit` (calling `_noise_range`) | histograms the differences and fits a Gaussian plus a line to the peak | `histx`, `histy`, `outx`, `outy` | b |
| `_dif_sep` | turns the differences into ternary values: rise, flat, fall | `tri_difx`, `tri_dify` | c (bottom), d |
| `_extract_fiber` (calling `_lined_up_marks`) | reads the ternary values row by row and column by column, and marks the patterns a fiber crossing makes | `tri_difx_fill`, `tri_dify_fill` | c (top), e, f |
| start of `_bg_generate` (Step 2<!--n:label-->) | combines the X and Y marks | `raw_mask` | g |

![How the first step of the background-correction mask marks fiber pixels](images/bg_gradient_marks.png)

Figure 2<!--n:label-->: Step 1<!--n:label--> on a synthetic height image, tilted and with noise, that
holds a fiber, a narrow fiber along the rows and a particle. The second line
of each panel's title names the variable drawn and, left of the arrow, the
function that makes it. The image panels
(a, d–g) and c are drawn on the pixels of the analysis image, the raw image
with its first row and column cut off (see the conventions). a: the height;
the dashed line is the row read in c, and the grey dashed lines in d and e are
the same row.
b: the histogram of the row differences $\Delta_x$ and the Gaussian plus line
fitted to it. The dotted lines are $\mu \pm \kappa\sigma$ (`threshold_factor`,
default 2.0<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.threshold_factor-->); differences beyond them become +1<!--n:label--> (orange, a rise) and −1<!--n:label--> (blue,
a fall). c: along that row, the height (top) and the ternary values (bottom).
Purple marks the run accepted by pattern 1<!--n:label--> on the fiber; pink marks a pattern-2<!--n:label-->
span of `noise_detect_factor` (default 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.noise_detect_factor-->) pixels or less, on the particle, which
is dropped. d: the ternary map of the rows; besides the fiber's two flanks,
noise sets scattered pixels to ±1<!--n:label-->. e, f: the marks of the row pass and of the
column pass. Purple marks are accepted by a pattern, green ones are short
pattern-2<!--n:label--> marks kept because they line up (`_lined_up_marks`), pink ones are
short marks dropped. The rows run along the narrow fiber and give it no mark;
the columns mark it, with short marks kept because they line up. g: the union
of e and f, which is the `raw_mask` that `_bg_generate` builds at the start of
Step 2<!--n:label-->. (Drawn by
`scripts/make_doc_figures.py` with the real `BGCalibrator`, which checks these
statements.)

The functions are explained below in the order of the table.

**`_difXY` — height differences of neighbouring pixels (the x axis of Figure 2<!--n:label--> b).**
`_difXY` takes first differences along each axis, $\Delta_x$ and $\Delta_y$.
Large absolute differences mark edges, which on this specimen means fiber
flanks.

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._difXY
# Along X: the height of the right pixel minus that of the left one
dif_x = image[:, 1:] - image[:, 0:-1]
# Along Y: the height of the lower pixel minus that of the upper one
dif_y = image[1:, :] - image[0:-1, :]
return dif_x, dif_y
```

**`_bg_fit` — fitting the histogram of the differences (Figure 2<!--n:label--> b).**
`_bg_fit` histograms each difference image into 150<!--c:afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_fit(bin_n)--> bins, counting how often
each difference value occurs. Most of the image is flat substrate, so most
neighbouring-pixel differences are small, noise-sized values that pile up into a
tall peak near zero. Where a step crosses a fiber flank the difference is large,
so those values appear, sparsely, in the tails on either side of the peak. A
**Gaussian plus a linear baseline** (a sloped base under the peak) is fitted to
this peak with the curve-fitting library `lmfit` to find its centre and width. Knowing the shape of the peak gives a yardstick for
telling a difference too large for substrate noise (the next step, `_dif_sep`).

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_fit
# The histogram of the X differences, over the noise range only
# np.histogram splits the range into bin_n bins, counts the values in each, and returns the counts (histx[0]) and the bin edges (histx[1])
histx = np.histogram(np.ravel(dif_x), bins=bin_n,
                     range=BGCalibrator._noise_range(dif_x))
...
# The centre value of each bin
h_arrayx = (histx[1][1:] + histx[1][:-1]) / 2
...
# The model: a Gaussian (the peak) plus a line (the base under it). Both are lmfit models, and adding two with + gives a model that fits their sum
bg = PolynomialModel(prefix='bg_', degree=1)
pV1 = GaussianModel(prefix='pv1_')
model = pV1 + bg
# Starting values: a flat base at zero, the peak centred on the median, its width from the interquartile range
pars_x = model.make_params()
pars_x['bg_c0'].set(0)
pars_x['bg_c1'].set(0)
pars_x['pv1_amplitude'].set(dif_x.size / 10)
pars_x['pv1_center'].set(np.median(dif_x))
pars_x['pv1_sigma'].set((np.percentile(dif_x, 75) - np.percentile(dif_x, 25)) / 1.349)
# Fit it to the histogram. lmfit's Model.fit uses nonlinear least squares (leastsq) by default, moving the parameters from their starting values
outx = model.fit(histx[0], pars_x, x=h_arrayx)
```

The pv1_amplitude of the code is the area of the Gaussian peak (the amplitude of
`lmfit.models.GaussianModel` is the area under the peak, not its height).
`dif_x.size / 10` is the value the fit starts from; the fit moves it.

The Gaussian's centre and width start from the median of the differences and
a robust width (the interquartile range divided by 1.349<!--n:literal in the quoted code-->). For a normal
distribution the interquartile range is 1.349<!--n:literal in the quoted code--> standard deviations, so the
quotient estimates the standard deviation. The Y fit is the same code on
`dif_y`.

The histogram does not span the full range of the differences. Its bin width
would then be set by the largest step in the image, a particle edge or a
feedback glitch, rather than by the noise, and the peak would fall into a few
bins, so the fitted width, and every threshold taken from it, would depend on
the most extreme pixel pair. `BGCalibrator._noise_range` instead spans the
median plus and minus 8<!--c:afm_nanofiber_analyzer/bg_calibrator.py::_NOISE_RANGE_SIGMAS--> robust standard deviations (the median absolute
deviation times 1.4826<!--n:literal in the quoted code-->, which neither the steps nor the fibers move), so
each of the 150<!--c:afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_fit(bin_n)--> bins is about 0.11<!--x:2 * 8 / 150--> of a deviation wide and the whole peak
lies inside. The differences outside the range only leave the fit: the next
step still classifies every pixel. This is the function whose range is passed
as `range=` at the start of the `_bg_fit` excerpt above.

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._noise_range
values = np.ravel(dif)
# The median of the differences
center = float(np.median(values))
# A robust standard deviation: the median absolute deviation times 1.4826. For a
# normal distribution the median absolute deviation is half the interquartile
# range, so this is the same conversion as dividing by half of the constant the
# interquartile range is divided by
scale = 1.4826 * float(np.median(np.abs(values - center)))
# When no spread can be measured, set no range (the full range is used)
if not np.isfinite(scale) or scale <= 0.0:
    return None
# A fixed number of robust standard deviations on either side of the median
half = _NOISE_RANGE_SIGMAS * scale
return center - half, center + half
```

X and Y are fitted independently because the noise differs
between the two directions. An AFM measures one row at a time by moving the tip
back and forth along a scan line (the fast-scan axis), and builds the image by
advancing the scan line one at a time (the slow-scan axis). In the image the row
direction (X) is usually the fast-scan axis and the column direction (Y) the
slow-scan axis. Pixels adjacent in Y are measured one scan-line time apart, so
their difference also carries the line-to-line height offsets that drift during
the scan produces.

**`_dif_sep` — the ternary map of rises, flats and falls (Figure 2<!--n:label--> c, bottom, and d).**
`_dif_sep` converts each difference image into a **ternary map** using the
fitted centre $\mu$ and width $\sigma$:

$$
\text{tri} = \begin{cases}
+1 & \Delta > \mu + \kappa\sigma \\
0 & \text{otherwise} \\
-1 & \Delta < \mu - \kappa\sigma
\end{cases}
$$

where $\kappa$ is `threshold_factor` (default 2.0<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.threshold_factor-->). So $\pm 1$ marks "this step is
too large to be substrate noise", calibrated per image rather than by a fixed
nm value. $\Delta$ is the height of the right (lower) pixel minus that of the
left (upper) one, so $+1$ is a step that rises when read from left to right (top
to bottom) and $-1$ one that falls; they are called a rise and a fall below.

The Y map is built the same way from the Y fit.

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._dif_sep
# μ − κσ and μ + κσ of the formula
outx_min = outx.best_values['pv1_center'] - self.threshold_factor * outx.best_values['pv1_sigma']
outx_max = outx.best_values['pv1_center'] + self.threshold_factor * outx.best_values['pv1_sigma']
...
# Below the lower bound a fall, above the upper bound a rise, otherwise flat
tri_difx = np.where(dif_x < outx_min, -1, 0) + np.where(dif_x > outx_max, 1, 0)
```

**`_extract_fiber` — marking the patterns a fiber crossing makes (Figure 2<!--n:label--> c, top, e and f).**
`_extract_fiber` then scans each row (for X) and each column (for Y) and
run-length encodes the ternary map, looking for two sign patterns that a ridge
crossing the scan line produces. What is searched for is a ridge (a crest higher
than its surroundings; the ridge of the comments in `_extract_fiber`), so both
patterns start with a rise (+1<!--n:label-->), and a valley (−1<!--n:label--> followed by +1<!--n:label-->) is not
searched for. Every row and every column is read from end to end. A row
(column) with fewer than 3<!--n:literal in _extract_fiber--> runs, which neither pattern can match, is skipped, and both patterns are looked
for only when another run follows them, so a pattern whose fall ends at the end
of the row (column) leaves no mark in that map.

- **Pattern 1<!--n:label--> — `[+1, 0, -1]`**: up the flank, flat over the crest, down the
  far flank. Accepted when the flat run is shorter than `fiber_detect_factor`
  (default 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.fiber_detect_factor--> pixels), i.e. the crest is narrow enough to be a fiber.
- **Pattern 2<!--n:label--> — `[+1, -1]`**: a sharp ridge with no resolved flat crest.
  Accepted when the span exceeds `noise_detect_factor` (default 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.noise_detect_factor--> pixels); this
  condition rejects short steps, spans of 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.noise_detect_factor--> pixels or less by default, as
  noise. A shorter span is still accepted when its mark lines up with the
  other marks of the same scan direction into an object longer than
  `noise_detect_factor` (explained below the code).

Pattern 1<!--n:label--> has no lower bound on length like that of pattern 2<!--n:label-->, so it also fires
on small noise steps; the small marks it leaves are removed in Step 2<!--n:label--> as
components of small area. Conversely, an object whose flat crest is
`fiber_detect_factor` pixels or longer (a thick fiber with a wide crest, or a
large flat-topped particle) matches neither pattern, receives no mark and stays
among the background candidates. Its height then enters the background
estimate, is subtracted along with the background, and the object comes out
too low after correction. Despite "factor" in their names,
`fiber_detect_factor` and `noise_detect_factor` are both lengths counted in
pixels.

The pixels from the start of the rising run to the end of the falling run are
marked as fiber, except the last pixel of the falling run (the marked range
stops before `arg_arr[vi + 3] - 1` for pattern 1<!--n:label--> and before
`arg_arr[vi + 2] - 1` for pattern 2<!--n:label-->). Each difference is placed at the right
(lower) pixel, so the last pixel of the falling run is the one after the
descent, already outside the fiber.
The X and Y results are combined by union in the next step (Figure 2<!--n:label--> g).

The figure below shows an example along one row (every nonzero difference is
taken to exceed the noise width). The bars are the heights of the pixels, and
each arrow is the difference between the heights of two neighbouring pixels.
The difference is placed at the right pixel, where the arrow ends. The ternary
row is orange for +1<!--n:label--> and blue for −1<!--n:label-->, and the marked pixels are purple.

![The heights, differences and ternary values of one row crossing a fiber, and the marks it receives](images/bg_row_example.png)

The rise (pixels 2–3<!--n:example-->), flat (pixel 4<!--n:example-->) and fall (pixels 5–6<!--n:example-->) match pattern 1<!--n:label-->, and
pixels 2–5<!--n:example--> are marked. The last pixel of the fall, pixel 6<!--n:example-->, has height 0<!--n:example--> and is
left unmarked.

The Y pass is the same code with rows and columns swapped:

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._extract_fiber
# The map of fiber marks, and the map of short marks whose span falls short
tri_difx_fill = np.zeros(tri_difx.shape)
short_x = np.zeros(tri_difx.shape, dtype=bool)
# Read the rows one at a time
for j in range(tri_difx.shape[0]):
    row = tri_difx[j, :]
    # Split the row into runs of one value where the value changes
    change_pos = np.where(np.diff(row) != 0)[0]
    # l_arr: the value of each run (rise, flat or fall)
    l_arr = np.empty(len(change_pos) + 1, dtype=row.dtype)
    l_arr[0] = row[0]
    l_arr[1:] = row[change_pos + 1]
    # arg_arr: where each run starts
    arg_arr = np.empty(len(change_pos) + 1, dtype=np.intp)
    arg_arr[0] = 0
    arg_arr[1:] = change_pos + 1
    n = len(l_arr)
    # A row of fewer than three runs, which neither pattern can match, is skipped unexamined
    if n < 3:
        continue
    # Pattern one: a rise, a flat and a fall in a row
    mask1 = (l_arr[:-3] == 1) & (l_arr[1:-2] == 0) & (l_arr[2:-1] == -1)
    # Accepted only when the flat run is shorter than fiber_detect_factor
    gap1_ok = (arg_arr[2:-1] - arg_arr[1:-2]) < self.fiber_detect_factor
    # Mark from the start of the rise to just before the end of the fall
    for vi in np.where(mask1 & gap1_ok)[0]:
        tri_difx_fill[j, arg_arr[vi]:arg_arr[vi + 3] - 1] = 1
    # Pattern two: a rise directly followed by a fall
    mask2 = (l_arr[:-2] == 1) & (l_arr[1:-1] == -1)
    # Accepted only when rise and fall together are longer than noise_detect_factor
    gap2_ok = (arg_arr[2:] - arg_arr[:-2]) > self.noise_detect_factor
    for vi in np.where(mask2 & gap2_ok)[0]:
        tri_difx_fill[j, arg_arr[vi]:arg_arr[vi + 2] - 1] = 1
    # A shorter one goes to the map of short marks for now
    for vi in np.where(mask2 & ~gap2_ok)[0]:
        short_x[j, arg_arr[vi]:arg_arr[vi + 2] - 1] = True
# Omitted: the same for the Y map, read column by column
...
# Add the short marks that line up with other marks into a long object
tri_difx_fill[self._lined_up_marks(tri_difx_fill, short_x)] = 1
tri_dify_fill[self._lined_up_marks(tri_dify_fill, short_y)] = 1
```

The span test of pattern 2<!--n:label--> measures a ridge along the scan line, and that is
the ridge's width only when the ridge crosses the line at right angles. A
fiber narrower than `noise_detect_factor` pixels that runs along the other axis
is crossed at right angles by every scan line. When its crest falls on a pixel rather
than between two, no flat run separates the rise from the fall, so pattern 1<!--n:label-->
does not match either, and the span test alone would leave the whole fiber
unmarked; its height would then be subtracted with the background. A fiber at
a few degrees from the axis meets the same condition along every stretch where
its crest passes over pixel centres. `_lined_up_marks` therefore measures the
object the short marks form instead of a mark's span within one scan line: a
short mark is kept when its component, connected through diagonal neighbours
as well (8<!--n:literal in the quoted code-->-connected), taken together with the other marks of the same
scan direction, has a maximum Feret diameter (the length of the segment joining the two points
farthest apart, `segmenter._max_extent_px`) above `noise_detect_factor`. The marks of a narrow
fiber continue along the fiber and pass, whatever its direction (green in
Figure 2<!--n:label--> f); an isolated
short mark, which is what a noise step leaves, is still rejected by the same
length. How the fibers along the axes fare is in
[Evaluation on particular data](validation.md) §1.12.

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._lined_up_marks
keep = np.zeros(short.shape, dtype=bool)
if not short.any():
    return keep
# Split the accepted and the short marks together into components, diagonal neighbours included
union = ((fill > 0) | short).astype(np.uint8)
# connectedComponentsWithStats numbers the connected pixels and returns the number of labels (the background gets one too and is counted), each pixel's label, a table with one row per label (left, top, width and height of the bounding box, and the pixel count), and the centroids
n_cc, labels, stats, _centroids = cv2.connectedComponentsWithStats(union, connectivity=8)
limit = self.noise_detect_factor
accepted = np.zeros(n_cc, dtype=bool)
# Only the components holding a short mark are examined
for k in np.unique(labels[short]):
    # The width and height of the component's bounding box
    w = stats[k, cv2.CC_STAT_WIDTH]
    h = stats[k, cv2.CC_STAT_HEIGHT]
    # A side longer than the limit: the maximum Feret diameter is longer too, so keep it
    if max(w, h) > limit:
        accepted[k] = True
    # Only the diagonal is longer: measure the maximum Feret diameter to decide
    elif np.hypot(w, h) > limit:
        x0 = stats[k, cv2.CC_STAT_LEFT]
        y0 = stats[k, cv2.CC_STAT_TOP]
        accepted[k] = _max_extent_px(labels[y0:y0 + h, x0:x0 + w] == k) > limit
# The short-mark pixels of the components kept
keep[short] = accepted[labels[short]]
return keep
```

The bounding box decides most components without the maximum Feret diameter: a box
whose diagonal is not longer than the limit cannot hold a longer one, so its
marks are dropped. The background-correction code imports this function from
`segmenter`, the same one the linearity filter of binarization uses (§2.3),
which is why the excerpt calls it without a prefix.

#### Step 2 — Correcting the background-correction mask: removing small components and mask dilation

In `_bg_generate`, two corrections are applied before the mask is used: small
components are removed from the mask, and what remains is grown outward
(dilation). Both `trendfill` and `spline1d` call `_bg_generate` (the
start of §1.3), so the two methods share these corrections.

![How small components are removed from the background-correction mask and the mask is dilated](images/bg_mask_cleanup.png)

Figure 3<!--n:label-->: Step 2<!--n:label--> on a synthetic height image, tilted and with noise, crossed
obliquely by 2<!--n:count--> straight fibers. The image is run through the real `BGCalibrator` 3<!--n:count--> ways:
with the defaults, without removing small components
(`min_mask_component_area` = 1<!--n:example-->) and without dilation (`mask_dilation` = 0<!--n:example-->). The
second line of each panel's title names the variable drawn and, left of the
arrow, the function that makes it (`_bg_generate` in the excerpt below,
`_bg_calibrate` in §1.4). a: the height. b to
e show the mask in translucent cyan over this height. b: the marks of Step 1<!--n:label-->
(the `raw_mask` of Figure 2<!--n:label--> g); besides the fibers, small marks on noise are
scattered over the whole image. c: the components smaller than
`min_mask_component_area` removed; the code overwrites `raw_mask` with
`keep[cc_labels]`. Noise marks with a larger area remain. d: the
mask dilated without the removal; every small mark grows into a square hole. e:
the mask with the removal, then dilated (default); the marks left in c grow in
the same way. d and e are the holes the calibrator leaves out of the background
candidates. f: the difference of the corrected height without the removal from
the default; it forms rectangles elongated along the rows, scattered over the
whole image. g, h: the height corrected without dilation and with it (default).
i: the corrected height along the green row of g and h; without dilation, both
sides of the right fiber fall below the background and its crest is lower.
(Drawn by `scripts/make_doc_figures.py` with the real `BGCalibrator`, which
checks that d and e match the calibrator's holes and that the difference in f
is present in each of the 4<!--n:count--> quarters of the image.)

**Removing small components.** Components of the mask smaller than
`min_mask_component_area` (default 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.min_mask_component_area--> pixels, 8<!--n:literal in the quoted code-->-connected) are dropped. The aim
is to remove the small marks (false positives) that the patterns of Step 1<!--n:label-->
place on noise (Figure 3<!--n:label--> b and c).
Without this, the dilation below expands each false positive into a square
$2d+1$ pixels on a side ($d$ is the dilation width `mask_dilation`, explained
next). Masked pixels are left out of the background candidates and, in
`trendfill`, filled from the surrounding background in §1.4, Step 3<!--n:label--> (such a
masked region is called a "hole" below). Dilating without the removal therefore
changes the reconstructed background, and with it the corrected height, where
an enlarged hole lies. The differences form rectangles elongated along the
rows, scattered over the whole image (Figure 3<!--n:label--> d and f).

Area separates these false positives for the following reason. The patterns of
Step 1<!--n:label--> (+1<!--n:label--> → 0<!--n:label--> → −1<!--n:label--> and +1<!--n:label--> → −1<!--n:label-->) can also fire on noise features a few
pixels in size, which scatter densely across noisy or wide-field images. Most of
these small marks come from pattern 1<!--n:label-->, as the length a mark covers within one
row shows:

- A pattern-1<!--n:label--> mark is at least 2<!--x:1 + 1 + 1 - 1--> pixels long (rise, flat and fall one pixel
  each, the last pixel left unmarked).
- A pattern-2<!--n:label--> mark accepted by its span runs for at least
  `noise_detect_factor` (default 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.noise_detect_factor-->) pixels within a single row. That already
  gives it an area of at least `min_mask_component_area` (default 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.min_mask_component_area--> pixels),
  so it is not dropped.
- A shorter pattern-2<!--n:label--> mark is kept only as part of an object longer than
  `noise_detect_factor`, but such an object can still have an area below
  `min_mask_component_area` when it is a thin diagonal.

Apart from that exception, with the two defaults, the components smaller than
`min_mask_component_area` come from pattern 1<!--n:label-->. Note that the two defaults are both
10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.min_mask_component_area-->, but they are separate parameters. Pattern 2<!--n:label--> makes small components too
when `noise_detect_factor` is lowered, and the stage-class constructor default
is 2<!--c:afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator.__init__(noise_detect_factor)-->, which is such a case.

**Mask dilation.** The mask is dilated by `mask_dilation` px (default 3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.mask_dilation-->). Fiber
*shoulder* pixels that `_extract_fiber` does not catch still carry residual
fiber height; leaving them in the background pool biases the estimate upward
and produces over-subtraction — a dark halo — on both sides of every fiber
(Figure 3<!--n:label--> g to i).

The small components are removed only when dilation is on (`mask_dilation` > 0<!--n:literal in the quoted code-->)
and `min_mask_component_area` is above 1<!--n:literal in the quoted code-->: without dilation a false
positive is not enlarged, so the cleanup is skipped. `tri_difx_fill[1:, :]` and
`tri_dify_fill[:, 1:]` bring the X and Y maps onto the grid of the image with its
first row and column cut off (see the conventions) before the union. The X map
places each difference at the right pixel, so its columns already match, but its
rows are still those of the raw scan, so its first row is dropped; the Y map is
the other way round and drops its first column.

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_generate
# Align the X and Y marks on one grid and join them (a mark in either is fiber; b in the figure above)
raw_mask = (np.abs(tri_difx_fill[1:, :]) + np.abs(tri_dify_fill[:, 1:])) > 0
# Remove the small components only when the mask is to be dilated
if self.mask_dilation > 0 and self.min_mask_component_area > 1:
    # connectedComponentsWithStats numbers the connected pixels and returns the number of labels (the background gets one too and is counted), each pixel's label, a table with one row per label (left, top, width and height of the bounding box, and the pixel count), and the centroids
    n_cc, cc_labels, cc_stats, _cc_centroids = cv2.connectedComponentsWithStats(
        raw_mask.astype(np.uint8), connectivity=8,
    )
    # Keep, background aside, the components of at least min_mask_component_area pixels (c in the figure above)
    keep = np.zeros(n_cc, dtype=bool)
    if n_cc > 1:
        keep[1:] = cc_stats[1:, cv2.CC_STAT_AREA] >= self.min_mask_component_area
    raw_mask = keep[cc_labels]
# Dilation: thicken with a square window reaching mask_dilation pixels in every direction (e in the figure above; d without the removal)
if self.mask_dilation > 0:
    kernel = np.ones(
        (self.mask_dilation * 2 + 1, self.mask_dilation * 2 + 1),
        dtype=np.uint8,
    )
    # dilate makes a pixel fiber when the window centred on it holds at least one fiber pixel
    fiber_mask = cv2.dilate(raw_mask.astype(np.uint8), kernel).astype(bool)
else:
    fiber_mask = raw_mask
```

A caller can also supply the mask itself. `BGCalibrator.calibrate_with_mask`
runs the same correction with a given mask. The detection of Step 1<!--n:label--> and the
cleanup and dilation above still run as usual, but the mask they produce is not
used: at this point it is replaced by the given mask. The given mask is used as
it is, without cleanup or dilation. What follows (§1.4, Step 3<!--n:label--> in `trendfill`,
the fill of §1.6 in `spline1d`) is unchanged. The bundle editor (`guis/GUI06_Bundle_Editor.py`) uses this to repeat the
correction with a mask corrected by hand; the analysis itself never supplies
one.

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_generate
# A given mask takes the place of the detected one
if self._given_fiber_mask is not None:
    fiber_mask = self._given_fiber_mask
```

### 1.4 `trendfill` — the default method

Named for what it does: subtract the trend, fill the holes. A parameter file
that records the retired spelling `inpaint` keeps running, because
`bg_calibrator.BG_METHOD_ALIASES` translates it to the current name.

The method builds the background-correction mask in Steps 1<!--n:label--> and 2<!--n:label--> of §1.3,
and in Step 3<!--n:label--> fills the holes to build the background and subtracts it from the
original. `_call_trendfill` makes these calls; the comments in the excerpt say
which step each line belongs to:

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._call_trendfill
# Step 1 (§1.3): find the fiber pixels
self._detect_fiber_mask(image.original_image)
# Step 2 (§1.3) and the first part of Step 3: clean and dilate the mask, fill the holes, build the background
self.bg_only, self.bg_sm = self._bg_generate(image.original_image, self.tri_difx_fill, self.tri_dify_fill)
# Omitted: set the other methods' intermediates to None, so that which method ran can be told
...
# The end of Step 3: subtract the background from the original
calibrated_image = self._bg_calibrate(image.original_image, self.bg_sm)
# Store the result (Storing the result, at the end of this section)
self._store(image, calibrated_image)
```

#### Step 3 — Fill, smooth, subtract

The holes are filled from their **nearest background pixel** (nearest in the
plane of the image, not only within the same row), found with
`scipy.ndimage.distance_transform_edt`. Because a background pixel's nearest
background pixel is itself, background pixels keep their values.

This fill copies nearby background values as they are, so inside a hole it
produces a flat surface that cannot reproduce a tilt. The trend fitted to the
background pixels only (§1.2; how it is fitted is under "Fitting the trend"
below) is therefore subtracted from the image before the fill.

The filled surface is smoothed along X with the Savitzky–Golay filter (§1.2) and
the trend is added back. This is the background, and `_bg_calibrate` subtracts it
from the original image.

![How trendfill fills the fiber holes](images/trendfill_fill.png)

Figure 4<!--n:label-->: Step 3<!--n:label--> on a synthetic height image that is tilted and bowed, with two
straight fibers along Y. The background-correction mask is given rather than detected, so the
figure does not depend on what the detection picks up in the synthetic noise;
the fill, the smoothing and the subtraction are those of the code below. Each
row is one step: on the left its image, on the right that image read along the
green dashed row, drawn in the same green; grey is an earlier image, drawn for
comparison. The background-correction mask (the holes) lies between the cyan lines, its left
and right edges (its other edges are outside the image), and the holes are
shaded in the same cyan in the graphs. The last line of the title of each image
on the left names the variable drawn and, left of the arrow, the function that
makes it (see the excerpts below); d is the value of an expression the code
uses without storing it in a variable. (a) The original height. (b) The trend,
the quadratic surface fitted to the background pixels only. (c) The original
minus the trend, with each hole filled from its nearest background pixel, so
its left half takes the value at its left edge and its right half the value at
its right edge. (d) c smoothed along each row with the Savitzky–Golay filter of
§1.2, with its window of
31<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_window--> px: the pixel noise and the steps in the holes are smoothed out.
(e) d with the trend added back is the background. (f) The original minus the
background. c and d are drawn on a narrower colour scale than the other images.
(Drawn by `scripts/make_doc_figures.py` with
`BGCalibrator.calibrate_with_mask`, which runs the method with a given mask.)

`_bg_generate` inverts the background-correction mask `fiber_mask` built in
§1.3, Step 2<!--n:label--> into `valid_mask`, which is True at the background pixels, and passes it
to the trend fit:

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_generate
# The image with its first row and column cut off (Conventions); a in the figure above
crop = original[1:, 1:]
# The background pixels alone (the holes hold no value)
bg_only = np.where(~fiber_mask, crop, float('nan'))
# Invert the background-correction mask: True at the background pixels
valid_mask = ~fiber_mask
# With no background pixel at all, the background is zero everywhere
if not valid_mask.any():
    return bg_only, np.zeros_like(crop, dtype=np.float64)
# Fit the trend to the background pixels only ("Fitting the trend" below); b in the figure above
bg_trend = self._fit_trend_surface(crop, valid_mask)
```

**Fitting the trend.** `_fit_trend_surface` fits a **second-order** surface, not a plane, because real
scans can be bowl-shaped as well as tilted (§1.1). Coordinates are
normalised to $[-1, 1]$ before the quadratic terms are formed (the comments in
the code below say why). If the background pixels are degenerate — all
on one row, say — `numpy.linalg.lstsq` would silently return a rank-deficient
solution, so the rank is checked explicitly and the fit falls back from
quadratic to plane to the mean background level.

With the coordinates normalised to $x_n, y_n \in [-1, 1]$, the fitted surface
is

$$
T(x, y) = a\,x_n^2 + b\,y_n^2 + c\,x_n y_n + d\,x_n + e\,y_n + g
$$

solved by least squares over the pixels where `valid_mask` is True, that is,
over the background pixels only. In `trendfill` these are the pixels outside
the background-correction mask, as the code above shows; `tophat` passes every
pixel (§1.5) and `spline1d` the pixels outside the background-correction mask
(§1.6) as `valid_mask`:

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._fit_trend_surface
h, w = image.shape
# The lines from y_grid to y_n make the x and y of the quadratic surface T(x, y), that is, the position of each pixel. The heights are in image, so the positions are prepared as arrays of the same shape.
# First, arrays holding each pixel's row number (y_grid) and column number (x_grid): x_grid[i, j] is the x coordinate of pixel image[i, j]
y_grid, x_grid = np.mgrid[0:h, 0:w]
# Rescale the coordinates so that the first pixel is -1 and the last is 1 (x and y each): these are x_n and y_n of the formula.
# Rescaling the coordinates does not change the surface that is fitted, only the values of its coefficients.
# Left as pixel numbers, x_grid would reach w - 1 and x_grid * x_grid its square, many orders of magnitude above the constant term ones, which is 1 everywhere.
# Columns of such different sizes in design below make the answer of lstsq more sensitive to rounding errors, so every term is kept near 1
x_n = x_grid / max(w - 1, 1) * 2.0 - 1.0
y_n = y_grid / max(h - 1, 1) * 2.0 - 1.0
# The term the constant g of the formula multiplies: 1 at every pixel
ones = np.ones_like(x_n)
# Only the heights of the background pixels are fitted: T of the formula is matched to these z
z = image[valid_mask]
# Try the quadratic surface (the six terms of the formula) first, then the plane
for terms in (
    # Terms of the quadratic surface, multiplied by the coefficients a, b, c, d, e, g of the formula in this order
    (x_n * x_n, y_n * y_n, x_n * y_n, x_n, y_n, ones),
    # Terms of the plane: the formula without its quadratic terms in x_n and y_n
    (x_n, y_n, ones),
):
    # The table design: one row per background pixel and one column per term of the formula, holding the term's value at that pixel
    design = np.column_stack([t[valid_mask] for t in terms])
    # Least-squares coefficients: those for which design times the coefficients best matches the background heights z (smallest sum of squared differences); coef holds them in the order of terms (a, b, c, d, e, g for the quadratic surface)
    coef, _residuals, rank, _singular = np.linalg.lstsq(design, z, rcond=None)
    # Return the surface only when its coefficients are uniquely determined
    if rank == design.shape[1]:
        # The sum of each coefficient times its term is T of the formula; terms are whole-image arrays, so the surface fitted to the background pixels is evaluated at every pixel, fiber pixels included
        return sum(c * t for c, t in zip(coef, terms))
# When neither is, return a flat surface at the mean background height
return np.full(image.shape, float(np.mean(z)), dtype=np.float64)
```

`_bg_generate` then fills the holes of the detrended image, smooths it and adds
the trend back:

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_generate
# Subtract the trend
detrended = crop - bg_trend
# For every pixel, the position of its nearest background pixel. distance_transform_edt returns, for each True pixel (hole), the position of the nearest False pixel (background); a background pixel gets its own position
nearest_idx = distance_transform_edt(
    fiber_mask, return_distances=False, return_indices=True,
)
# Fill the holes with that pixel's value; c in the figure above
bg_int = detrended[tuple(nearest_idx)]
# Smoothed along X (§1.2; d in the figure above) and with the trend added back, this is the background (e in the figure above)
# savgol_filter (the Savitzky–Golay filter) fits, along each row, a polynomial of degree savgol_polyorder by least squares to every window of savgol_window pixels and replaces the window's centre value by the polynomial's value there
bg_sm = signal.savgol_filter(
    bg_int, self.savgol_window, self.savgol_polyorder,
) + bg_trend
return bg_only, bg_sm
```

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._bg_calibrate
# Subtract the background from the original with its first row and column cut off; f in the figure above
height_bgcalib = original[1:, 1:] - bg_sm
return height_bgcalib
```

#### Storing the result — the final median filter (optional)

Every method can apply a 3<!--n:literal in the quoted code-->×3<!--n:literal in the quoted code--> median
filter to the background-subtracted image, enabled by `apply_median` (default
off). It suppresses impulse-like residual noise, but it also blunts the
sharpest height features: on a ridge running along a row or a column, the
median of a 3<!--n:literal in the quoted code-->×3<!--n:literal in the quoted code--> window centred on the crest is the height one pixel to
the side (three of its nine samples are on the crest), so a narrow fiber's
crest comes out low, by an amount that depends on the fiber's direction. The filtered image is therefore only the one segmentation (§2) and
skeletonization (§3) read, `detection_image`; the stored `calibrated_image`,
from which the centerline and every height are read, is never filtered.
`BGCalibrator._store` is the last step of every method:

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._store
# The stored heights are never median-filtered
image.calibrated_image = calibrated_image
# The heights binarization and skeletonization read: median-filtered only when apply_median is on
# medianBlur replaces each pixel by the median of the 3×3 window centred on it
image.detection_image = (
    cv2.medianBlur(np.asarray(calibrated_image, dtype=np.float32), ksize=3)
    if self.apply_median else calibrated_image
)
```

### 1.5 `tophat` — fast, mask-free

`_call_tophat` estimates the background as a morphological **opening** with a
disk-shaped structuring element (a `cv2.MORPH_ELLIPSE` with equal axes) of
diameter `tophat_se_size` (default 25<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.tophat_se_size--> px).

An opening is two steps run one after the other. It removes narrow bumps and
leaves everything else as it was. The erosion and dilation here act on height
values; they are not the dilation of the black-and-white mask in §1.3.

1. **Minimum filter (erosion).** Each pixel is replaced by the lowest value
   inside the disk around it. A peak narrower than the disk is replaced by the
   low values beside it and disappears; a wider peak only loses its rim.
2. **Maximum filter (dilation).** Each pixel is replaced by the highest value
   inside the disk around it. The rim of the wide peak comes back; the narrow
   peak removed in step 1<!--n:label--> is gone and does not.

`_call_tophat` applies these two steps to the detrended image and puts the
trend back; that is the background. Unlike the other two methods it does not
smooth the background (§1.2). The shape of the opening is the estimate itself,
and smoothing it along X would blur the edges of a structure wider than the
disk, which the opening keeps in the background, and leave a hump inside the
edge and a dip outside it after the subtraction. Figure 5<!--n:label--> draws these steps in
order.

![Each step of tophat as an image and along a row](images/tophat_steps.png)

Figure 5<!--n:label-->: each step when the real `BGCalibrator` with `bg_method='tophat'` is run on
a synthetic height image with a tilt and a bow (a narrow fiber, a fiber close to
the disk's width and a round aggregate wider than the disk, with noise). The two
fibers have the same height and the same (Gaussian) form and differ only in
width. On the left is the image, on the right the graph along its green dashed
row; grey is the earlier step it is compared with. The last line of each
panel's title is what the panel corresponds to in `_call_tophat` (the excerpt
below). (a) The original height. (b) The trend, fitted to every pixel, fibers
included. (c) The original minus the trend. The trend was fitted with the
fibers and the aggregate in it, so the substrate lies a little below
0<!--n:definition--> nm, by an amount that varies with position. The cyan circles in the image are
the disk that d and e apply, at the image's scale: the one on the narrow fiber
is wider than the fiber and reaches the substrate beside it, the one on the
fiber close to the disk's width does not reach the substrate and rests on the
fiber's flanks, and the one in the aggregate lies wholly on the aggregate. The
cyan lines of the graph, at the place and width of the circles, show the
height the disk pushed up from below leaves there as background (the value of
the opening).
(d) The minimum filter of c. The narrow fiber is gone and takes the substrate's
height; the fiber close to the disk's width loses its top and becomes a low
hump; the aggregate loses its edges and becomes narrower. (e) The maximum
filter of d: this is the opening. The aggregate's edges come back; what d cut
from the fibers does not. Of the fiber close to the disk's width, only the
lower part is in the opening. (f) The background: e with the trend put back.
(g) The original minus the background and minus the median of the whole image.
The narrow fiber remains at nearly its full height; the fiber close to the
disk's width remains lower, by the lower part that went into the opening. The
aggregate is almost entirely gone, its edges included. (Drawn by `scripts/make_doc_figures.py`, which checks that the
minimum filter followed by the maximum filter is the code's opening, that the
steps give the background and the calibrated image the code stored, the
outcome each title states, and where the three circles lie.)

Here the fibers are the peaks narrower than the disk (the narrow fiber of
Figure 5<!--n:label-->): the opening removes them
and leaves the substrate, which is taken as the background. The disk therefore
has to be larger than the widest fiber in the image. That is the condition to
meet; 2–3<!--n:rule of thumb from the tophat_se_size docstring--> times the typical fiber width is a rule of thumb for a size
that meets it. A fiber wider than
the disk is not removed, stays in the background, and is subtracted along with
it. A fiber close to the disk's width loses its lower part to the background
and comes out lower by that much (the fiber close to the disk's width in
Figure 5<!--n:label-->). The residual `original - opening` is what image processing calls the white
top-hat transform.

This method builds no background-correction mask, so the trend surface is fitted over every
pixel, fibers included (`_fit_trend_surface` is passed a `valid_mask` that is
True at every pixel; how it fits is in §1.4, Step 3<!--n:label-->). The opening is taken of the detrended image, and the
trend is restored afterwards. The fibers bias the trend surface upward, but an
offset that is the same everywhere passes unchanged through the opening and
does not change the result; only the spatial variation of the bias remains in
it (the comments of `_call_tophat`):

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._call_tophat
# The disk of diameter tophat_se_size. getStructuringElement with MORPH_ELLIPSE gives a window shaped as the disk inscribed in a square of that size (which pixels near the circle it includes is decided by how OpenCV draws it)
se = cv2.getStructuringElement(
    cv2.MORPH_ELLIPSE,
    (self.tophat_se_size, self.tophat_se_size),
)
# Fit the trend to every pixel, fibers included (§1.4, Step 3); b of the figure above
bg_trend = self._fit_trend_surface(
    original, np.ones(original.shape, dtype=bool),
)
# Open the detrended image (the first point below); c to e of the figure above
# MORPH_OPEN of morphologyEx is the opening: each pixel becomes the minimum in its window, then each pixel of that result the maximum in its window
opened_detrended = cv2.morphologyEx(
    (original - bg_trend).astype(np.float32), cv2.MORPH_OPEN, se,
).astype(np.float64)
# With the trend added back, the opening is the background, not smoothed; f of the figure above, and b of the figure below subtracts it from the original
self.bg_open = opened_detrended + bg_trend
# The same array, under the name the other methods give their background
self.bg_sm = self.bg_open
# Subtract the background from the original, first row and column cut off (Conventions)
calibrated_image = original[1:, 1:] - self.bg_sm[1:, 1:]
# Subtract the image median (the second point below); up to here is g of the figure above
calibrated_image -= np.median(calibrated_image)
```

Two details are not optional:

**It removes the tilt (the trend) before opening.** Within one disk radius of
the border the disk sticks out of the image and the values outside cannot be
used: the minimum filter takes its minimum from the part that remains inside,
and the maximum filter cannot restore the result. On a flat image the values
outside would equal those inside, so losing them changes nothing. On a tilted
image they differ, so the opening departs from the plane and a band is left
along the uphill edge ([Evaluation on particular data](validation.md) §1.4).
Removing the tilt first removes what this departure comes from (Figure 6<!--n:label-->).

![Opening a tilted image as it is](images/tophat_tilt.png)

Figure 6<!--n:label-->: a synthetic tilted image with two narrow fibers, opened as it is (a)
and with the trend removed first, as `_call_tophat` does (b). Both panels show
the original minus the opening (the opening subtracted in b is `bg_open` of
the code, the background `_call_tophat` subtracts). The last line of the titles of a and b gives how
they correspond to `_call_tophat`. The tilt is exaggerated for the drawing. (c) The dashed row of a around a
fiber. On the slope the flat disk stops where its downhill end touches, so away
from the fibers the opening follows the slope. Under the fiber it is held up by
the fiber and stops above the substrate below it, so the background is raised
there and the fiber comes out lower. (d) The same row at the uphill edge. The
disk's centre cannot leave the image, so the highest disk there is centred on
the edge, with its outer half outside the image. Its height is that of the
slope one radius inside the edge, and the gap between it and the slope is the
band. (e) The height left along the row. Opened as it is, the fibers are lower
and the band rises toward the edge; with the trend removed first, neither
appears. (Drawn by `scripts/make_doc_figures.py`; in c and d the disks are
drawn at the height of the OpenCV erosion with the structuring element of
`_call_tophat`.)

**It re-centres by the median afterwards.** An opening is a *lower-envelope*
estimator: over a noisy substrate it tracks the local noise minima, so after
subtraction the substrate floats above zero by roughly the noise-envelope
depth. Subtracting the image median brings it back to 0<!--n:definition--> nm, which is what makes
`global_threshold`, `low_threshold`, and `bp_height` mean the same thing here
as under the interpolating methods, which pass through the middle of the noise.
The median is robust while fibers cover less than about half the image.

### 1.6 `spline1d` — for line-noise-dominated scans

`_call_spline1d` uses the background-correction mask of §1.3 (the same as `trendfill`'s), then fills the
holes (the pixels hidden by fibers) one image row or column at a time with a
1<!--n:definition-->-D B-spline of degree `spline1d_degree` (default 2<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spline1d_degree-->) (the cases filled with straight lines
instead are given below). With `spline1d_axis` at its default `'x'`, each row is
filled from the background values to its left and right in the same row; with
`'y'`, each column is filled from the background values above and below it in
the same column. Below, "row (column)" means a row with `'x'` and a column with
`'y'`. Where the spline is used, it is not a curve forced
through the points but a smooth curve passing near them (a smoothing spline):
the code calls pandas' `interpolate(method='spline')`, which hands the values to
`scipy.interpolate.UnivariateSpline` without a smoothing factor `s`, so scipy's
default (the number of points) applies and the curve can deviate from the
points. That default amounts to a root-mean-square deviation of at most
1<!--n:definition--> nm, so whether knots enter is decided by the size of the deviations with
heights measured in nm. On the 3<!--n:count--> bundled scans no row received an interior
knot, and the fill was a least-squares quadratic (degree 2<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spline1d_degree-->) fitted to each
row ([Evaluation on particular data](validation.md) §1.13). Only the hole pixels are filled; at this step the background pixels
keep their values. Rows (columns) do not affect one another: each is filled
from its own samples only, so the filled background keeps the level specific to
that row (column). In the usual geometry, where the rows are the fast-scan
axis, one image row is one scan line, and the level kept with `'x'` is the
scan-line offset (the
horizontal stripes that drift and the like produce during the scan). The offset
is part of the background, so subtracting the background removes the stripes
as well. On either axis, the
Savitzky–Golay smoothing that follows acts along X (along the rows) only, so
with `'y'` the level kept for each column is then averaged with the columns
within `savgol_window` pixels beside it. On the test inputs, `'y'` did not
remove horizontal stripes and instead left horizontal bands across the whole
image ([Evaluation on particular data](validation.md) §1.5). On images with
vertical stripes, made by rotating those inputs by 90<!--n:definition-->°, `'y'` did not remove
the scan-line offsets either (§1.5 there).

As in `trendfill`, the trend fitted to the background pixels is subtracted
before the fill and added back **after** the Savitzky–Golay smoothing. It is
subtracted so that the filler does not have to reproduce the sample's tilt or
distortion. It is added back after the smoothing because at the default order
1<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_polyorder--> the filter does not reproduce a quadratic bend along X: smoothing the
trend-restored surface would shift the background by an amount proportional to
the trend's curvature along X, the same everywhere inside a row and varying
with position within the window at each row end.
Its size on the test inputs is in [Evaluation on particular data](validation.md) §1.7.

The default axis is `'x'` (the two axes are compared on the test inputs in
[Evaluation on particular data](validation.md) §1.5). A row (column) with fewer than `spline1d_degree` + 1<!--n:literal in the quoted code--> valid
samples (values not hidden by fibers), or a degree below 2<!--n:literal in the quoted code-->, is filled
linearly instead: by the straight line joining the nearest valid samples on
either side of the hole, which passes through them and smooths nothing.
Choosing degree 1<!--n:parameter value named in the text--> therefore fills every row (column) this way, and no
smoothing spline is used.

The ends of a row (column) are deliberately **not extrapolated with a shape**.
Beyond its first or last valid sample there is background data on one side only.
`_spline1d_fill` holds, across each end run, the **mean of
that row's (column's) nearest `end_window` background samples**, with `end_window` set to
`savgol_window` (default 31<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_window-->). With `spline1d_axis` at its default `'x'`, this mean fills the parts
beyond the left and right ends of each row; with `'y'`, the parts above the top
and below the bottom of each column.
Averaging many samples keeps pixel noise out of that level. Only a row (column) with fewer than two
valid samples is left unfilled; its pixels are filled from the nearest
background pixel in 2<!--n:definition-->-D.

Figure 7<!--n:label--> draws these steps one by one and compares them with `trendfill`
filling the same holes.

![Each step of spline1d, and trendfill filling the same holes](images/spline1d_fill.png)

Figure 7<!--n:label-->: the steps of `_call_spline1d` on a synthetic height image that is
tilted, has a height offset of its own on every scan line (one image row is one
scan line), and holds a fiber along Y and an aggregate that runs off the left
end of every row; then `trendfill` on the same image. The background-correction
mask was given rather than detected, as in Figure 4<!--n:label-->; the fill, the smoothing and
the subtraction are those of the code below. Both methods are given the same
mask, so they share the trend and differ only in the fill. In rows a to f of the
figure, one row is one step: on the left its image, on the right that image
read along the green dashed row, drawn in the same green. Grey is an earlier
image drawn for comparison. The cyan lines are the edges of the
background-correction mask (holes), and the plots shade the holes in the same
cyan. The last line of each image's title names the variable drawn and, left of
the arrow, the function that makes it (`_call_trendfill` and `_bg_generate` in
§1.4, `_call_spline1d` in the excerpt below). (a) The original height. (b) The
trend, a quadratic surface fitted to the background pixels only. (c) The
original minus the trend, each hole filled by `_spline1d_fill` from the values
of its own row. The stripes of the scan-line offsets run through the filled
holes as through the background. The dashed row lies below the trend; its inner
hole takes this row's smoothing spline and its end run on the left the mean of
the 31<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_window--> background values of the row nearest the end, so both stay at this
row's level. (d) c smoothed along X with the Savitzky–Golay filter of §1.2
(window 31<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.savgol_window--> pixels); the stripes remain. (e) d with the trend added back: the
background. (f) The original minus the background: the stripes are subtracted
with the background, and the fiber and the aggregate remain. (g), (h) The
original minus the background of `spline1d` and of `trendfill`, side by side on
the colour scale of f: on the aggregate `spline1d` leaves no stripe, `trendfill`
one on every row. (i) The dashed row with the trend removed, and the holes each
method filled. `spline1d` holds the mean described in c; `trendfill` fills most
of the end run with values of edge pixels of other rows. (j) Down the violet
dashed column of g and h, which lies under the aggregate on every row: the background each method builds there
(trend removed), scan line by scan line, and the true background, known because
the image is synthetic. `spline1d` follows the true background row by row;
`trendfill` departs from it. The images c and d are drawn on a narrower colour
scale than the others. (Drawn by `scripts/make_doc_figures.py`, which checks
that these steps give the background and the corrected image the code stores.
It runs each method with a given mask through
`BGCalibrator.calibrate_with_mask`.)

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._call_spline1d
# The same background-correction mask as trendfill (§1.3, Step 1 and Step 2)
self._detect_fiber_mask(original)
# The background built here is discarded; only which pixels are background is used
self.bg_only, _ = self._bg_generate(original, self.tri_difx_fill, self.tri_dify_fill)
# Omitted: clear the other method's intermediate
...
# The image with its first row and column cut off (Conventions); a in the figure above
crop = original[1:, 1:]
# The pixels that hold a value in bg_only, the pixels outside the background-correction mask, are the background pixels
valid_mask = ~np.isnan(self.bg_only)
# Omitted: with no background pixel, the trend and the background are zero everywhere
...
# Subtract the trend fitted to the background pixels only (§1.4, Step 3; b in the figure above), and leave the fiber pixels empty; the green line of c in the figure above
bg_trend = self._fit_trend_surface(crop, valid_mask)
detrended = np.where(valid_mask, crop - bg_trend, float('nan'))
# Fill each row (column) with a spline, holding a constant level at its ends (the function below); c in the figure above
bg_int = self._spline1d_fill(
    detrended, axis=self.spline1d_axis, order=self.spline1d_degree,
    end_window=self.savgol_window,
)
# Fill anything still empty from the nearest background pixel in two dimensions
unfilled = np.isnan(bg_int)
if unfilled.any():
    nearest_idx = distance_transform_edt(
        ~valid_mask, return_distances=False, return_indices=True,
    )
    # The detrended values (the same as detrended). The 0.0 on fiber pixels is a placeholder that is never used, because the nearest pixel is always a background pixel
    nearest = np.where(valid_mask, crop - bg_trend, 0.0)[tuple(nearest_idx)]
    bg_int = np.where(unfilled, nearest, bg_int)
# Omitted: keep the background before smoothing (trend restored) as an intermediate result
...
# Smoothed along X (§1.2; d in the figure above), then with the trend added back, this is the background (e in the figure above)
# savgol_filter (the Savitzky–Golay filter) fits, along each row, a polynomial of degree savgol_polyorder by least squares to every window of savgol_window pixels and replaces the window's centre value by the polynomial's value there
self.bg_sm = signal.savgol_filter(
    bg_int, self.savgol_window, self.savgol_polyorder,
) + bg_trend
# Subtract the background from the original (Conventions); f in the figure above
calibrated_image = original[1:, 1:] - self.bg_sm
```

`_spline1d_fill` fills each row (column) as follows; `line` in the code holds
its values:

```python
# source: afm_nanofiber_analyzer/bg_calibrator.py::BGCalibrator._spline1d_fill
# Fill one row (column) at a time (each column of work is one line; for 'x' the array has been transposed)
for c in range(work.shape[1]):
    line = work[:, c]
    # The valid samples (pixels with a value) and their number
    valid = ~np.isnan(line)
    n_valid = int(valid.sum())
    # A row (column) with too few valid samples is left unfilled
    if n_valid < 2:
        continue
    s = pd.Series(line)
    # Fill only the pixels without a value, by a smoothing spline (with enough valid samples and a high enough degree) or a straight line; pixels with a value (background) stay as they are. What pandas puts beyond both ends is replaced below
    if n_valid >= order + 1 and order >= 2:
        filled = s.interpolate(method='spline', order=order,
                               limit_direction='both')
    else:
        filled = s.interpolate(method='linear', limit_direction='both')
    filled = filled.to_numpy(copy=True)
    # The positions of the first and last valid samples. np.flatnonzero lists, in increasing order, the positions where valid is true
    valid_pos = np.flatnonzero(valid)
    first, last = valid_pos[0], valid_pos[-1]
    # Replace the values beyond both ends by a constant level, the mean of the background values nearest the end (no extrapolation)
    k = max(1, min(end_window, n_valid))
    filled[:first] = np.mean(line[valid_pos[:k]])
    filled[last + 1:] = np.mean(line[valid_pos[-k:]])
```

### 1.7 Choosing a method

| `bg_method` | Use when | What it computes |
|---|---|---|
| `trendfill` (default) | General use. Excludes fibers from the background pool, so it does not eat into them. | The background-correction mask from a histogram fit of the gradients (`lmfit`), the trend fit, the fill, and the smoothing. |
| `tophat` | When the background-correction mask of `trendfill` does not work: for instance, when the corrected image shows dark rims along both sides of the fibers (the mask misses the fiber shoulders, §1.3 Step 2<!--n:label-->) or when false detections from noise remain in the mask, which changes the corrected height in rectangles elongated along the rows (§1.3 Step 2<!--n:label-->). It removes less of the height offsets between scan lines than `trendfill`, so horizontal stripes of the raw scan remain ([Evaluation on particular data](validation.md) §1.11). Because its background is an opening, a band of scan lines higher than the lines around it and narrower than the disk is, like a fiber, left out of the background and remains after the background is subtracted (§1.5). | No background-correction mask: only the trend fit and the opening. |
| `spline1d` | Scans with prominent line noise (height offsets between scan lines, produced by drift during the scan or by feedback trouble). | All of `trendfill`'s mask detection and `_bg_generate`, then a one-dimensional spline per row (or column). |

A stored parameter file that selects a method no longer available
(`spline2d`) is reported by name by `bg_calibrator.BG_METHOD_REMOVED`, and the
run stops rather than substituting a survivor — silently swapping in another
method would change the numbers a stored `_param.json` reproduces.

---

## 2. Binarization

**Code:** `afm_nanofiber_analyzer/segmenter.py` — `Segmenter.__call__`.
**Reads:** `detection_image` (or `calibrated_image` when there is none; §1.4, Storing the result). **Writes:** `binarized_image`.

This stage decides, for every pixel of the background-corrected height image,
whether it is fiber or not. Its result is a black-and-white image marking the
fiber pixels (the mask). It first marks pixels by height thresholds (§2.1), then
removes what is not fiber step by step (§2.2–§2.5); optionally it recovers
missed fibers (§2.6), and finally it fills small gaps (§2.7).

The stage is a chain of filters. Each one is a separate method so its output
can be inspected while tuning, and each output stays on the `Segmenter` (the
names after `self.` in the excerpt below); the final output goes to the
`ProcessedImage` handed to the next stage instead.

`Segmenter.__call__` wires them in this order. Every height it reads is from
`detection_image`, the calibrated heights after the optional median filter
(§1.4, Storing the result), or from `calibrated_image` when there is none; the code calls these
heights `heights`.

The comments in the excerpt say which step each line is and which section
explains it.

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter.__call__
# The heights read (heights): after the median filter, else the calibrated ones
heights = getattr(image, "detection_image", None)
if heights is None:
    heights = image.calibrated_image
# Step 1: mark pixels by height thresholds (§2.1); reads the heights
self.binary_image = self._binaryzation(
    heights, self.global_threshold, self.wsize_localbin
)
# Step 2: remove components that are too small (§2.2)
self.no_small_binary_image = self._remove_small_fragments(self.binary_image, self.area_min)
# Step 3: remove components that are not line-like (§2.3)
self.no_linear_binary_image = self._remove_nonlinear_objects(
    self.no_small_binary_image, self.h_length, self.h_sratio
)
# Step 4 (optional): break fragments joined by thin bridges (§2.4)
if self.apply_no_connecting:
    self.no_connecting_binary_image = self._remove_connecting_fragments(
        self.no_linear_binary_image
    )
else:
    # When skipped, the result of step 3 is passed on as it is
    self.no_connecting_binary_image = self.no_linear_binary_image
# Step 5: remove components that are too low (§2.5); reads the heights
self.no_low_binary_image = self.remove_low_component(
    heights, self.no_connecting_binary_image
)
# Step 6 (optional): recover missed fibers (§2.6); reads the heights
# Returns only the recovered pixels, all false when skipped
self.ridge_recovered_image = self._recover_missed_ridges(
    heights, self.no_low_binary_image, nm_per_px, pixel_aspect,
)
# Add the pixels of step 6 to the mask of step 5 (| is a pixel-wise OR)
recovered_union = self.no_low_binary_image | self.ridge_recovered_image
# Step 7: fill small gaps with a closing (§2.7)
# Despite its name, this is the stage's final result, handed to the next stage
# closing applies a closing, a dilation followed by an erosion. No window is given, so it uses the cross of the centre and its upper, lower, left and right neighbours
no_small_binary_image4 = closing(recovered_union).astype(bool)
image.binarized_image = no_small_binary_image4
```

Only steps 1<!--n:label-->, 5<!--n:label--> and 6<!--n:label--> read the heights (`heights`); the other steps receive only
the mask of the step before. The final **closing** thickens the mask (dilation)
and then thins the result by the same amount (erosion). This fills narrow gaps
and small holes in and between fibers (Figure 15<!--n:label--> in §2.7 shows how).

`nm_per_px` (the X pixel size) is computed by the caller from the scan size and
the number of columns of the calibrated image, and passed in. The callers are
`pipeline.process_file` and, when GUI06 runs binarization again,
`BundleEditor.compute`. `pixel_aspect` (the pixel aspect ratio) is also derived
from the scan size. The 2<!--n:count--> values are read only by ridge recovery
(§2.6). When the scan size is unknown, `nm_per_px` is `None` and ridge recovery
is not run.

### 2.1 Two thresholds, ANDed

`_binaryzation` requires a pixel to pass **both** tests:

$$
\text{mask} = (h > t_{\text{global}}) \;\wedge\; (h > t_{\text{local}}(x,y))
$$

The symbols of the formula are these in the code:

| Formula | Code | Meaning |
|---|---|---|
| $h$ | `image` | the pixel's height (nm); the `heights` that `Segmenter.__call__` passes |
| $t_{\text{global}}$ | `global_threshold` | the global threshold (nm), one value for the whole image |
| $t_{\text{local}}(x,y)$ | `threshold_local(image, wsize_localbin)` | the local threshold (nm), a different value at every pixel |
| $\wedge$ | `&` | a pixel-wise AND: true only where both are true |

The code computes the formula in 3<!--n:count--> parts.

**The global threshold.** `global_threshold` (default 0.3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.global_threshold--> nm) is an absolute height
above the substrate — this is the number that makes background correction
load-bearing.

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._binaryzation
# The global test: true where the height exceeds the global threshold
binary_global = image > global_threshold
```

**The local threshold.** `skimage.filters.threshold_local` is called with its
defaults, so the local threshold is a Gaussian-weighted mean of the heights
around the pixel, and it changes from place to place. `wsize_localbin` (default
17<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.wsize_localbin--> px) sets the standard deviation $\sigma$ of that Gaussian: with $w$ for
`wsize_localbin`, $\sigma = (w - 1)/6$, which is 2.67<!--x:(17 - 1) / 6--> px by default. The weights
are cut off at $4\sigma$ from the centre, the default of scikit-image's Gaussian
filter, so by default they reach 11<!--x:floor(4 * (17 - 1) / 6 + 0.5)--> px from the centre and cover a square of
23<!--x:2 * floor(4 * (17 - 1) / 6 + 0.5) + 1--> px. The weighted mean is not taken over a square of `wsize_localbin` =
17<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.wsize_localbin--> px. A pixel is compared with that mean directly, with nothing added to it (an
offset of 0<!--n:library default (skimage.filters.threshold_local offset)-->).

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._binaryzation
# The local threshold: a Gaussian-weighted mean of the surrounding heights (one value per pixel)
local_threshold = threshold_local(image, wsize_localbin)
# The local test: true where the height exceeds that mean
binary_local = image > local_threshold
```

**Both.** Finally the two tests are ANDed, and only the pixels that pass both
are taken as fiber.

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._binaryzation
# Fiber only where both tests are true (& is a pixel-wise AND)
binary_final = binary_global & binary_local
return binary_final
```

Requiring both is deliberate: the local test alone would promote noise in an
empty region (where it only has noise to compare against), which the global
test removes. What survives is higher than the global threshold above the
substrate and higher than the weighted mean of its surroundings.

The local test is there to narrow the mask to the upper part of each fiber's
cross-section. A fiber's cross-section is a hill, so a pixel low on its flank lies
below the weighted mean of a window that also covers the crest, and is dropped.
With the global test alone the mask reaches down the flanks. Two fibers running
close together then join through their flanks into one component, and the
skeleton runs between them; background texture that touches a flank joins the
fiber's mask and leaves a side branch on the skeleton. Trimming the flanks
separates both. How much this changes the masks of the bundled scans is shown in
[Evaluation on particular data](validation.md) §2.4.

![The global and the local height test, and both together](images/binarize_thresholds.png)

Figure 8<!--n:label-->: the two tests of `_binaryzation` on a synthetic background-corrected
height image holding two fibers close together, a single fiber and empty
substrate with noise. The last line of each panel title is the code in
`Segmenter._binaryzation` that makes the panel (the function it calls and the
variable that holds its result; for a, the input image). a: the height; the blue dashed line on the colour bar is
`global_threshold`, and the green dashed line is the row read in b. b: along
that row, the height, `global_threshold` (default 0.3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.global_threshold--> nm, blue dashed) and
the local threshold (purple); the strips below mark the pixels above each, and
above both (cyan). c–e paint the pixels above each test on a white background.
c: the global test alone joins the two close fibers through their flanks into
one component. d: the local test alone marks noise all over the empty
substrate. e: both tests, the mask of this step: the two close fibers are kept
apart, the empty substrate stays empty, and the single fiber's mask is narrower
than in c in every row. (Drawn by `scripts/make_doc_figures.py`, which compares
the two tests ANDed with `Segmenter._binaryzation` and checks these outcomes.)

### 2.2 Area filter

`_remove_small_fragments` drops 8<!--n:literal in the quoted code-->-connected components with area
$\le$ `area_min` (default 100<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.area_min--> pixels) and then applies a 3<!--n:literal in the quoted code-->×3<!--n:literal in the quoted code--> median blur, which
removes isolated single pixels and smooths ragged component edges.

First the mask is split into components and the small ones are removed:

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_small_fragments
out_binary_image = binary_image.copy()
# Split the marked pixels into components and number each one (its label);
# label_image holds every pixel's label, stats a table with one row per label (left, top, width and height of the bounding box, and the pixel count), n_labels the number of labels (the background gets one too and is counted)
# The last argument, 8, makes diagonal neighbours connected
n_labels, label_image, stats, centers = cv2.connectedComponentsWithStats(
    np.uint8(out_binary_image), 8
)
# The number of pixels (the area) of each label
areas = stats[:, cv2.CC_STAT_AREA]
# The labels whose area is at most area_min
small_labels = np.where(areas <= area_min)[0]
# Set the pixels of those labels to false (not fiber). np.isin is true where a pixel's label is one of small_labels
mask_remove = np.isin(label_image, small_labels)
out_binary_image[mask_remove] = 0
```

Components are 8<!--n:literal in the quoted code-->-connected (the last argument of
`cv2.connectedComponentsWithStats`). Label 0<!--n:library convention (cv2 background label)--> stands for all unmarked pixels (the
background). The code does not leave the background label out, so when the
background has `area_min` pixels or fewer (when most of the image is marked),
the background is among the labels selected. Its pixels are false already, so
this changes nothing.

Then a median filter is applied and the result turned back into true and false:

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_small_fragments
# The median filter (each pixel replaced by the median of the 3×3 window centred on it), applied after turning true and false into numbers
out_binary_image = cv2.medianBlur(out_binary_image.astype(np.float32), ksize=3)
# Back to true and false
return out_binary_image.astype(bool)
```

`cv2.medianBlur(..., ksize=3)` gives each pixel the median of the 3<!--n:literal in the quoted code-->×3<!--n:literal in the quoted code--> window
around it. The mask holds only two values, true and false, so at a pixel away
from the image border this is a majority vote: the pixel is fiber when at least
5<!--x:(3 * 3 + 1) / 2--> of the 9<!--x:3 * 3--> pixels of the window are, and not fiber otherwise.

![The area filter removing specks of noise and smoothing the edge of the mask](images/binarize_area_filter.png)

Figure 9<!--n:label-->: the binarization of §2.1 at the defaults and `_remove_small_fragments` with
the default `area_min` = 100<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.area_min--> px, on a synthetic height image (two crossing
fibers, noise with a standard deviation of 0.12<!--n:example--> nm, and small grains 0.7<!--n:example--> nm
high). The last line of each panel title names the code that does the step (the
function, the functions it calls, and the variable that holds its result). a: the height. b: the mask of §2.1
(grey). Besides the fibers, small specks are scattered as many components, and
the edge of the fibers is ragged. c: the components of `area_min` pixels or
fewer are removed (magenta); the crossing fibers are one large component and
stay. d: the 3<!--n:literal in the quoted code-->×3<!--n:literal in the quoted code--> median filter that follows removes bumps on the edge
(magenta) and fills dents (blue). e: the square of d, before the median. A pixel
becomes fiber when 5<!--n:example--> or more of the 9<!--n:example--> pixels of the window centred on it are
fiber, and background when 4<!--n:example--> or fewer are; the figure shows the window of one
filled and one removed pixel. The outcome is drawn as outlines, so the fiber
pixels in each window can be counted. (Figure: `scripts/make_doc_figures.py`,
drawn with the real `Segmenter._binaryzation` and
`Segmenter._remove_small_fragments`, checking that the output equals the
3<!--n:literal in the quoted code-->×3<!--n:literal in the quoted code--> median and every count and outcome shown.)

### 2.3 Linearity filter

`_remove_nonlinear_objects` asks whether a component looks like a *line*.
Fibers do; contamination particles and tip artefacts do not.

- Components with an area of 1000<!--n:literal in the quoted code--> pixels or more are kept without testing. This
  saves time: cropping a large component and running the Hough transform on it is
  slow. On the test inputs, testing the large components would have removed none
  of them, so skipping the test did not change the result
  ([Evaluation on particular data](validation.md) §2.6). A large non-linear
  object, such as a big contamination blob, is still kept untested.
- Components whose maximum Feret diameter is shorter than `h_length` (default 20<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.h_length--> px)
  are removed: they cannot contain a line of the required length. The maximum
  Feret diameter (`_max_extent_px`) is the length of the segment joining the two
  points of the component farthest apart, measured here as the longest distance
  between two corners of the component's pixels. Despite the word "diameter", it is
  not the width of a fiber. It is used rather than the
  sides of the bounding box because a bounding box is axis-aligned: for a
  component lying diagonally its sides are up to $\sqrt{2}$ times shorter than
  the component, so the same shape would pass or fail depending on its angle.
- Otherwise the component is examined as follows.
  - **Outline**: the component's bounding box, with a one-pixel margin added, is
    Canny-edged (Canny's method extracts an image's edges;
    Canny, 1986<!--n:citation-->, *IEEE Trans. Pattern Anal. Mach. Intell.* 8<!--n:citation-->(6<!--n:citation-->), 679–698<!--n:citation-->).
  - **Finding lines**: the outline is run through a Hough line transform. The Hough transform describes a
    straight line by two numbers (the parametrization of Duda and Hart, 1972<!--n:citation-->,
    *Comm. ACM* 15<!--n:citation-->, 11–15<!--n:citation-->), its distance from the origin and the angle of
    its normal (the perpendicular dropped onto it from the origin), and counts, for every candidate straight line, the edge points
    lying on it; that count is the line's "votes", and a line with many votes (a
    Hough peak) has many of the outline's points on it. Lines longer than
    `h_length` are taken (how votes are read as a length is explained below, and
    how lines too close to each other are handled in the explanation of
    min_distance and min_angle below), and their votes are summed.
  - **Score and verdict**: the score is

    $$
    s_{\text{ratio}} = \frac{\sum \text{Hough peak accumulator votes}}{\sum \text{edge pixels}}
    $$

    which grows the more the outline follows long straight lines. It is not a
    fraction: one outline point votes for many lines at slightly different angles
    and offsets, so the summed votes can exceed the number of outline pixels and
    $s_{\text{ratio}} > 1$ can occur. A component is removed when $s_{\text{ratio}} <$ `h_sratio`
    (default 0.5<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.h_sratio-->). (The code also requires a pixel count below 1000<!--n:literal in the quoted code-->,
    but the first item has already set aside components of 1000<!--n:literal in the quoted code--> pixels or more,
    so this does not change the result.)

![The quantities the linearity filter uses](images/binarize_linearity_terms.png)

Figure 10<!--n:label-->: the quantities the linearity filter uses, on a synthetic gently bent piece.
The last line of each panel title names the code in
`Segmenter._remove_nonlinear_objects` that computes the quantity (the functions it calls and
the variable that holds the result). a: the maximum Feret diameter. b: the outline. c: examples of the lines the Hough
transform tries, each with its votes (the number of outline pixels lying on it). d: of
the lines taken, the 1<!--n:count--> with the most votes, and the outline pixels that voted for it
(orange). e: all the lines taken and s_ratio. `_DENOM_EPS`, added to the denominator of s_ratio, is a small
number that keeps an empty outline from dividing by 0<!--n:example-->. h_length and h_sratio are
settings, with defaults of 20<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.h_length--> px and 0.5<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.h_sratio-->. (Drawn by
`scripts/make_doc_figures.py`, which reads the votes of c from the accumulator of
`skimage.transform.hough_line` and checks that the orange pixels of d number the
line's votes and that s_ratio equals the score `Segmenter._remove_nonlinear_objects`
records for the piece.)

![The maximum Feret diameter and the Hough score of six components](images/binarize_linearity.png)

Figure 11<!--n:label-->: the linearity filter on 6<!--n:count--> synthetic components, with the defaults
`h_length` = 20<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.h_length--> px and `h_sratio` = 0.5<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.h_sratio-->. The top row shows the Feret test,
the middle and bottom rows the score test; d is the piece of Figure 10<!--n:label-->. The meaning of the colours is
below the panels, each verdict at the top left of its panel, and the values it was
computed from below the panel. The last line of each row heading names the code in
`Segmenter._remove_nonlinear_objects` that does the test (the functions it calls and the
variable that holds the result); in the legend, what follows the colon is the code that
computes the element, and in the values, the name in parentheses is the variable that holds
the value. The bounding box is used to crop the component, not in the length test. The outline (blue) is `skimage.feature.canny` on the
crop with its one-pixel margin. (Drawn by `scripts/make_doc_figures.py`, which runs
the six components through `Segmenter._remove_nonlinear_objects` and checks each
verdict, each score, and that the bottom row is in descending order of the score.)

The code of `_remove_nonlinear_objects` follows, in the order it runs. Label
0<!--n:library convention (cv2 background label)--> is the background, so the components are examined from label 1<!--n:library convention (cv2 labels after the background)-->. A component of
1000<!--n:literal in the quoted code--> pixels or more is kept untested (the first item above).

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_nonlinear_objects
out_binary_image = binary_image.copy()
# Split into components (as in §2.2)
n_labels, label_image, stats, centers = cv2.connectedComponentsWithStats(
    np.uint8(out_binary_image), 8
)
# Examine the components one at a time, leaving out the background
for i in range(1, n_labels):
    # The left column, top row, width and height of the bounding box, and the pixel count
    left, top, width, height, area = stats[i]
    # A large component is kept untested (the first item above)
    if area >= 1000:
        continue
```

The edge map is built from the component's own pixels, not from the whole mask
inside the bounding box. A
bounding box is axis-aligned, so a diagonal fiber's box is large and mostly
empty and neighbouring objects land inside it often; cropping the whole mask
let their outlines enter both sides of the $s_{\text{ratio}}$ fraction, and a
component's verdict could turn on what happened to lie near it.

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_nonlinear_objects
    # Crop the bounding box and make only this component's pixels in it true
    target = label_image[
        top : top + height, left : left + width
    ] == i
```

The maximum Feret diameter is the longest distance between two vertices of the convex
hull (the smallest convex polygon enclosing all the points) of the corners of
the component's pixels. The pixel in column $x$ and row
$y$ covers the square from $x$ to $x+1$ and from $y$ to $y+1$, so with `dx` and
`dy` each set to 0<!--n:literal in the quoted code--> and 1<!--n:literal in the quoted code--> the code gets the 4<!--n:count--> corners of every pixel. The
2<!--n:count--> points farthest apart are always hull vertices, so only the vertices need
to be compared.

```python
# source: afm_nanofiber_analyzer/segmenter.py::_max_extent_px
# The rows and columns of the component's pixels
ys, xs = np.nonzero(mask)
# The four corners of every pixel (column, row)
corners = np.concatenate(
    [np.column_stack((xs + dx, ys + dy)) for dx in (0, 1) for dy in (0, 1)]
).astype(np.float32)
# The vertices of the convex hull (the smallest convex polygon holding every point) of all the corners
hull = cv2.convexHull(corners).reshape(-1, 2).astype(float)
# The coordinate differences of every pair of vertices
gaps = hull[:, None, :] - hull[None, :, :]
# The largest of their distances is the maximum Feret diameter
return float(np.sqrt((gaps ** 2).sum(axis=-1)).max())
```

Back in `_remove_nonlinear_objects`, this value makes the first decision.

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_nonlinear_objects
    # Shorter than h_length: removed without the Hough test (the second item above)
    if _max_extent_px(target) < h_length:
        out_binary_image[label_image == i] = 0
        continue
```

The crop is padded with a margin of one empty pixel on every side.
`skimage.feature.canny` does not mark the outermost
pixels of an image as edges, so without the margin the parts of a component's
border that lie on the sides of its bounding box would not be counted as
outline. A band running straight along the rows or columns has both of its long
borders there: without the margin no long line would be found and the band
would be removed although it is straight.

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_nonlinear_objects
    # Pad with an empty margin, then find the outline; the sigma given means no Gaussian blur before it
    # canny (the Canny method) takes as outline candidates the pixels where the gradient magnitude is a maximum along the gradient direction, groups the candidates into connected sets by low_threshold, and makes true only the sets holding a pixel whose magnitude is at least high_threshold
    target_edge = canny(
        np.pad(target, 1), sigma=0, low_threshold=0, high_threshold=1
    )
```

The arguments low_threshold and high_threshold of `skimage.feature.canny` are
the 2<!--n:count--> thresholds applied to the gradient magnitude (the hysteresis
thresholds that link edges).

A line's votes are the number of outline pixels on it, and the number of pixels
a straight line of a given length holds depends on its angle. A digital line
along a row or a column has one pixel per pixel of length; one at 45<!--n:definition-->° has one
pixel per diagonal step, which is $\sqrt{2}$ long. In general a line of length
$L$ at angle $\theta$ holds $L \max(|\cos\theta|, |\sin\theta|)$ pixels
(the same factor for the angle `skimage.transform.hough_line` reports, which is
that of the line's normal). A line is therefore taken when

$$
\text{votes} > h_{\text{length}} \max(|\cos\theta|, |\sin\theta|),
$$

that is, when the length its votes amount to exceeds `h_length`, whatever its
angle. `skimage.transform.hough_line_peaks` is called with the smallest of these
thresholds, $h_{\text{length}} / \sqrt{2}$ (a line at 45<!--n:definition-->°), and each peak it
returns is then tested at its own angle. Comparing the votes with `h_length`
itself would ask a diagonal line to be up to $\sqrt{2}$ times longer than one
along an axis. How far the verdict on a straight rod still depends on its angle
is measured in [Evaluation on particular data](validation.md) §2.5.

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_nonlinear_objects
    # In hough_line (the Hough transform), every outline pixel gives one vote to every straight line through it; a line is described by the angle of its normal and its distance from the origin
    # The table of votes h, and its steps (angle of the normal theta, distance from the origin d)
    h, theta, d = hough_line(target_edge)
    # Pick the peaks of the table with their votes and angles; threshold is the smallest of the per-angle thresholds
    # min_distance and min_angle are how many steps of distance and of angle, at least, separate the peaks picked
    accums, angles, _ = hough_line_peaks(
        h, theta, d,
        min_distance=max(1, linegap),
        min_angle=1,
        threshold=h_length / np.sqrt(2),
    )
    # max(|cos θ|, |sin θ|) of the formula
    pixels_per_length = np.maximum(np.abs(np.cos(angles)), np.abs(np.sin(angles)))
    # True for the peaks that satisfy the inequality above
    long_enough = accums > h_length * pixels_per_length
```

One further detail: `h_length` is used twice in this function, both times as a
length in pixels: as the shortest maximum Feret diameter a component may have, and as
the length a Hough line must exceed. In the second role the comparison is
strict — a line whose votes equal the threshold at its angle is not taken —
which is also how `skimage.transform.hough_line_peaks` applies its own
`threshold` argument.

`linegap` in the code is an argument of this function with a default of 1<!--c:afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_nonlinear_objects(linegap)-->
(`Segmenter.__call__` does not pass it, so the default always applies). In
`skimage.transform.hough_line_peaks`, the arguments min_distance and min_angle
give how close two lines may be and still count as separate peaks, in steps of
the distance from the origin and in steps of the angle. First, only a line with
the most votes within ±min_distance distance steps and ±min_angle angle steps
of itself becomes a candidate. Candidates are then picked in order of their
votes, and once one is picked, no candidate within the same range of it is
picked. Both are 1<!--n:literal in the quoted code--> step here, and a step is 1<!--n:library default (skimage.transform.hough_line grid)--> px of distance and
1<!--n:library default (skimage.transform.hough_line grid)-->° of angle (the defaults of `skimage.transform.hough_line`), so of lines lying
within 1<!--n:library default (skimage.transform.hough_line grid)--> px of one another in position and 1<!--n:library default (skimage.transform.hough_line grid)-->° in angle, at most
1<!--n:count--> is picked, while a line 2<!--x:1 + 1--> or more steps away in either one can be
picked as a separate peak even when it differs only slightly in position or
tilt; this is also why
$s_{\text{ratio}} > 1$ can occur.

Finally the score $s_{\text{ratio}}$ is computed, and the component is removed
when it is below `h_sratio`:

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_nonlinear_objects
    # The numerator of the formula: the summed votes of the peaks that satisfy the inequality
    total_length = float(np.sum(accums[long_enough]))
    # The denominator is the number of outline pixels; the constant added is tiny and keeps the division valid when there is no outline
    s_ratio = total_length / (np.sum(target_edge) + _DENOM_EPS)
    # Record the score of every component in turn
    self.h_sratio_list.append(s_ratio)
    # Remove the component when its score falls short of h_sratio (the third item above)
    if s_ratio < h_sratio and np.sum(target) < 1000:
        out_binary_image[label_image == i] = 0
```

`np.sum(target)` in the condition is the component's pixel count; why this
condition does not change the result is given in the third item above.

Bent or kinked fiber pieces, whose outline does not follow long straight lines,
score low and can be removed when their area is below 1000<!--n:literal in the quoted code--> pixels. What the
filter removed on the test inputs, real fiber pieces included, is shown in
[Evaluation on particular data](validation.md) §2.5. An analysis that counts
short fiber pieces should keep this in mind.

### 2.4 Weak-connection cleanup (off by default)

`_remove_connecting_fragments` erodes the mask (by one pixel up, down, left and
right), drops components at or below
`area_min_connecting` pixels (default 3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.area_min_connecting-->), dilates back, and applies a closing (§2.7). The intent is
to break fragments joined by a one-pixel-wide bridge. It runs only when
`apply_no_connecting` is true, which is **not** the default. The closing at the
end joins fragments again only where, with the bridge removed, the gap between
them is too narrow for the cross-shaped window to fit (§2.7).

![Pieces joined by a thin bridge becoming separate components](images/binarize_connecting.png)

Figure 12<!--n:label-->: `_remove_connecting_fragments` with `apply_no_connecting` on, on a
synthetic mask. The top row (a, b) is the result, the bottom row (c–e) its steps. The last line
of each panel title names the code that does the step (the function, the functions
it calls, and the variable that holds its result).
a: 2<!--n:count--> pieces joined by a bridge 1<!--n:example--> px wide, with a small lump on the bridge; the
whole is 1<!--n:count--> component. b: afterwards the mask is 2<!--n:count--> components. In c–e, grey is
the mask going into the step, a magenta outline a pixel the step removed, and
blue a pixel it added. c: the erosion removes 1<!--n:count--> layer of the pixels that touch
background; the bridge 1<!--n:example--> px wide goes here. d: the components of at most
`area_min_connecting` = 3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.area_min_connecting--> px left after the erosion (what is left of the lump)
are removed. e: the dilation grows what is left with the same window. Of the
bridge only the pixel next to each piece comes back, and the corner pixels of
the pieces do not come back. The closing (§2.7) that follows changes nothing
here. (Figure: `scripts/make_doc_figures.py`, repeating the calls to draw the
mask between the steps and checking that their result equals the output of the
real `Segmenter._remove_connecting_fragments`.)

The erosion and the dilation use a cross of the pixel and its 4<!--n:count--> orthogonal
neighbours (`scipy.ndimage.generate_binary_structure` in 2<!--n:literal in the quoted code--> dimensions with
connectivity 1<!--n:literal in the quoted code-->):

```python
# source: afm_nanofiber_analyzer/segmenter.py::_CROSS_FOOTPRINT
# generate_binary_structure makes a window describing connectivity: the first argument is the number of dimensions, and the value of the second gives the three-by-three cross of the centre and its upper, lower, left and right neighbours
_CROSS_FOOTPRINT = generate_binary_structure(2, 1)
```

The erosion (`scipy.ndimage.binary_erosion`) counts the pixels outside the image
as fiber (`border_value=1`), so a component touching the image border is not
eroded from the border, only where it meets real background. The dilation
(`scipy.ndimage.binary_dilation`) counts them as background (this function's
default).

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._remove_connecting_fragments
out_binary_image = binary_image.copy()
# Erosion: shave one layer off with the cross (keeping only the pixels whose window is all fiber); outside the image counts as fiber
out_binary_image = binary_erosion(
    out_binary_image, structure=_CROSS_FOOTPRINT, border_value=1
)
# Split into components (as in §2.2)
n_labels, label_image, stats, centers = cv2.connectedComponentsWithStats(
    np.uint8(out_binary_image), 8
)
for i in range(1, n_labels):
    # The last value is the component's pixel count
    *_, area = stats[i]
    # Remove the components of at most area_min_connecting pixels
    if area <= self.area_min_connecting:
        out_binary_image[label_image == i] = 0
# Dilation: back to the original width with the same cross (a pixel becomes fiber when its window holds at least one fiber pixel); outside the image counts as background
out_binary_image = binary_dilation(out_binary_image, structure=_CROSS_FOOTPRINT)
# The closing (as in §2.7)
out_binary_image = closing(out_binary_image).astype(bool)
return out_binary_image
```

### 2.5 Height filter

`remove_low_component` removes any component whose **maximum** height over the
calibrated image is below `low_threshold` (default 1.8<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.low_threshold--> nm). A component is kept
as soon as one of its pixels reaches `low_threshold`, so the test asks how high
the component rises at its highest point, not how high it is along its length.
A low strand in the same component as a fiber or particle that reaches the
threshold is therefore kept with that fiber or particle, while a component that stays below `low_threshold` everywhere is removed
whatever its shape. What the filter removes from the bundled scans is described
in [Evaluation on particular data](validation.md) §2.7.

![The components the height filter keeps and removes](images/binarize_height_filter.png)

Figure 13<!--n:label-->: `remove_low_component` with the default `low_threshold` = 1.8<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.low_threshold--> nm on a
synthetic height image holding 2<!--n:count--> fibers whose crest rises and falls along them,
and a low, wide lump. For this figure the mask is the pixels higher than
0.5<!--n:example--> nm, so that the low fiber and the lump are in it (the real binarization
uses the thresholds of §2.1). The last line of each panel title names the code that does the step (the
function, the functions it calls, and the variable that holds its result).
a: the background-corrected height; the black dashed line on the colour bar is
`low_threshold`. b: the result, the mask after the filter in black and white
(white: fiber) as GUI01 shows a mask; the grey dashed lines outline the
components removed. Only fiber 1<!--n:label--> is left; fiber 2<!--n:label--> and the low lump are removed.
c: the components of the mask (1<!--n:count--> colour each) and the highest pixel of each
(black ring). d: the crest of the 2<!--n:count--> fibers along them (in each column, the
height of the highest pixel of the component) and `low_threshold` (dashed). The
crest of fiber 1<!--n:label--> falls below `low_threshold` in places, but its highest pixel
reaches it, so the fiber is kept whole, the low places included. Fiber 2<!--n:label-->
reaches it nowhere and is removed. (Figure: `scripts/make_doc_figures.py`, drawn with the
real `Segmenter.remove_low_component`, checking that exactly the components
whose highest pixel reaches the threshold are kept, and that the crest pixels
of fiber 1<!--n:label--> below the threshold are kept with it.)

As a formula, a component $C$ is kept when

$$
\max_{p \in C} h(p) \ge t_{\text{low}},
$$

where $h$ is the height (`height_image` in the code, the `heights` that
`Segmenter.__call__` passes) and $t_{\text{low}}$ is `low_threshold`.

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter.remove_low_component
out_binary_image = binary_image.copy()
# Split into components (as in §2.2)
n_labels, label_image, data, centers = cv2.connectedComponentsWithStats(
    np.uint8(out_binary_image), 8
)
# When the only label is the background there is no component: return the mask as it is
if n_labels <= 1:
    return out_binary_image
# Every label except the background
labels = np.arange(1, n_labels)
# The largest height of each label (the left-hand side of the formula)
max_heights = ndi_maximum(height_image, labels=label_image, index=labels)
# The labels whose maximum falls short of low_threshold
low_labels = labels[np.asarray(max_heights) < self.low_threshold]
# Set their pixels to false. np.isin is true where a pixel's label is one of low_labels
if low_labels.size > 0:
    out_binary_image[np.isin(label_image, low_labels)] = 0
return out_binary_image
```

`ndi_maximum(...)` is `scipy.ndimage.maximum`. The comparison is `<`, so a
component whose maximum equals `low_threshold` exactly is kept.

### 2.6 Ridge recovery (off by default)

`_recover_missed_ridges` is a second pass aimed at fibers the thresholding
chain missed *entirely*. A ridge is an elongated raised structure, like a
mountain ridge; here it means a fiber. It runs only when `ridge_recovery` is
true (off by default), and only when the pixel size (how many nm one pixel is)
is known, because its settings are physical lengths. The pixel size is known
when the scan size is recorded, for example in the input file.

1. A **Frangi** filter (a filter that emphasizes elongated structures such as
   blood vessels; Frangi et al., 1998<!--n:citation-->, MICCAI, *Lect. Notes Comput. Sci.*
   1496<!--n:citation-->, 130–137<!--n:citation-->) runs at several scales (the thickness of structure looked
   for): five scales geometrically spaced between `ridge_min_width_nm` and
   `ridge_max_width_nm` converted to pixels. Working in physical units means
   one setting describes the same structure at any scan resolution.
2. The response is thresholded by **hysteresis** (keeping the parts above a high
   threshold and the parts connected to them above a low threshold; Canny,
   1986<!--n:citation-->), with the high level from
   Otsu's method (the level at which the histogram splits into the two most
   clearly separated groups; Otsu, 1979<!--n:citation-->, *IEEE Trans. Syst. Man Cybern.*
   9<!--n:citation-->(1<!--n:citation-->), 62–66<!--n:citation-->) and the low level from the triangle method (draw
   a line from the histogram's peak to the end of the distribution and take
   the level where the histogram lies farthest from that line; Zack et al.,
   1977<!--n:citation-->, *J. Histochem. Cytochem.* 25<!--n:citation-->(7<!--n:citation-->), 741–753<!--n:citation-->). The code uses
   `skimage.filters.threshold_otsu` and `skimage.filters.threshold_triangle`.
3. The pixels already accepted as fiber are removed **before** the rest is split
   into connected components. A long fiber that touches an already-found fiber
   at one point is then still recovered. Taking instead only the candidate
   components that do not touch the existing mask at all would discard such a
   fiber whole — and the longer a fiber, the more likely it touches.
4. Surviving components are kept when the length of their skeleton times the
   pixel size reaches `ridge_min_length_nm` (default 100<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.ridge_min_length_nm--> nm). This default is an
   empirical choice that no evaluation supports. The length is measured as
   follows.
   - **Skeleton**: each component is thinned with `skimage.morphology.thin`, as
     the binarized mask is (§3.1), inside its bounding box with an empty margin
     of one pixel.
   - **Path**: the length (`_skeleton_path_length_px`) is taken along the
     longest path through that skeleton, found by two shortest-path sweeps over
     its 8<!--n:definition-->-connected pixels (from any pixel to the farthest one, and from there
     to the farthest again), so the side branches that thinning grows near the
     ends of a wide region, whose number changes with the ridge's direction, are
     not counted.
   - **Length along the path**: along the path it is the corner-count estimate
     of Vossepoel and Smeulders (1982<!--n:citation-->, *Comput. Graph. Image Process.* 20<!--n:citation-->(4<!--n:citation-->),
     347–364<!--n:citation-->): 0.980<!--c:afm_nanofiber_analyzer/segmenter.py::_LENGTH_WEIGHT_ORTHOGONAL--> per orthogonal step and 1.406<!--c:afm_nanofiber_analyzer/segmenter.py::_LENGTH_WEIGHT_DIAGONAL--> per diagonal step, less 0.091<!--c:afm_nanofiber_analyzer/segmenter.py::_LENGTH_WEIGHT_CORNER|-v-->
     per step whose direction differs from the one before, which corrects for
     the staircase a line between the axes and the diagonal forms. A count of
     its pixels reads a diagonal segment about $\sqrt{2}$ times short; this
     length does not, though no estimate from the pixels reads every direction
     exactly the same.

The Frangi filter is isotropic: one scale is one width in pixels in every
direction. On a scan whose X and Y pixel sizes differ, it would therefore look
for a different physical width across a fiber running along X than along Y, and
a step along the skeleton would not be as long along Y as along X. So when the pixel aspect (the Y
pixel size over the X pixel size, `bundle_schema.pixel_aspect`) is not 1<!--n:definition-->, the
heights and the accepted mask are first resampled along Y onto square pixels as
wide as an X pixel (`segmenter._to_square_pixels`; heights linearly, the mask
by the nearest row), all four steps run there, and the recovered mask is mapped
back onto the scan's rows (`segmenter._from_square_pixels`), less the pixels
already accepted. On square pixels nothing is resampled.

The scale range of the Frangi filter defaults to `ridge_min_width_nm` = 3.0<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.ridge_min_width_nm--> nm
and `ridge_max_width_nm` = 20.0<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.ridge_max_width_nm--> nm.

It is off by default so that re-analysing with an older parameter file does not
change the numbers. A field missing from a parameter file is filled with the
`ProcParams` default when the file is loaded (`pipeline.merge_params_dict`). A
file written before this feature existed has no `ridge_recovery` field, so an
enabled default would add a step that did not exist when the file was written.
When on, the Frangi filter dominates the cost of this stage.

![Ridge recovery finding faint fibers the thresholds missed](images/binarize_ridge_recovery.png)

Figure 14<!--n:label-->: the real `Segmenter` with `ridge_recovery` on, run on a synthetic height
image (sampling interval 2<!--n:example--> nm/px, noise with a standard deviation of 0.08<!--n:example--> nm).
Under a fiber 2.2<!--n:example--> nm high lie 3<!--n:count--> fibers 1.5<!--n:example--> nm high, below the default
`low_threshold`. The last lines of the titles of b and c name the method that does the step
and the variable that holds its result; the code of each of steps 1<!--n:label--> to 4<!--n:label--> in b (the
functions it calls and the variables that hold their results) is written below the
legend. a: the height.
The black dashed line on the colour bar is `low_threshold`, and the faint fibers
lie below it. b: steps 1<!--n:label--> to 4<!--n:label-->, on the mask after §2.5 (cyan), which holds only
the tall fiber. The candidates of steps 1<!--n:label--> to 3<!--n:label--> lie outside it. The pixels already
in the mask are removed first, so the candidate of the right-hand fiber, which
touched the tall fiber, is left as a component of its own. In step 4<!--n:label--> the length
of the skeleton (black) of each faint fiber is compared with
`ridge_min_length_nm` = 100<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.ridge_min_length_nm--> nm: the 2<!--n:count--> long ones are recovered (green) and the
short one is not (blue). The small pieces left along the edge of the tall fiber
(violet) are too short as well and are not recovered. c: the result, the final
mask of the binarization (`binarized_image`, after the closing of §2.7) in black
and white (white: fiber) as GUI01 shows a mask. It holds the tall fiber and the
2<!--n:count--> long faint fibers; the grey dashed line outlines the short candidate, which is
not in it. (Figure: `scripts/make_doc_figures.py`, repeating each step with the
same calls and checking that the recovered pixels equal those of the real
`Segmenter`, and that its final mask holds the mask after §2.5 and the
recovered fibers and nothing of the short candidate.)

The code follows, in the order of the steps above.

**Preparation.** The last argument of `_to_square_pixels` is
1<!--n:literal in the quoted code--> for linear interpolation between rows (for heights) and 0<!--n:literal in the quoted code--> for the nearest row
(for a mask).

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._recover_missed_ridges
# An all-false mask, returned when nothing is recovered
empty = np.zeros_like(binary_image, dtype=bool)
# No recovery: ridge_recovery is false, or the pixel size is missing or not positive
if not self.ridge_recovery or not nm_per_px or nm_per_px <= 0:
    return empty
# The scan's row count and the accepted mask, used to map back onto the scan's rows at the end
rows = np.asarray(binary_image).shape[0]
original_binary = np.asarray(binary_image, dtype=bool)
# When the pixels are not square, resample the heights and the mask onto square pixels
resampled = float(pixel_aspect) != 1.0
if resampled:
    calibrated_image = _to_square_pixels(
        np.asarray(calibrated_image, dtype=np.float64), pixel_aspect, 1)
    binary_image = _to_square_pixels(original_binary, pixel_aspect, 0)
```

**Step 1<!--n:label--> (Frangi filter).** The code limits the range of scales, the
settings converted to pixels: the smallest scale is never
below 0.6<!--n:literal in the quoted code--> px, and the largest is at least 1.5<!--n:literal in the quoted code--> times the smallest.
The range is divided into 5<!--n:literal in the quoted code--> geometrically spaced values, both ends included.

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._recover_missed_ridges
# The range of scales, the settings in pixels (with a floor, and a floor on the ratio of the top to the bottom)
lo = max(0.6, self.ridge_min_width_nm / nm_per_px)
hi = max(lo * 1.5, self.ridge_max_width_nm / nm_per_px)
# Geometrically spaced scales over the range, both ends included
sigmas = np.geomspace(lo, hi, 5)
# Look for bright (high) ridges; a NaN or an infinity in the output becomes a finite value
# frangi (the Frangi filter) computes, for each pixel, how much it looks like an elongated ridge from the second derivatives of the heights blurred at each scale of sigmas (the eigenvalues of the Hessian matrix), and returns the largest value over the scales
response = np.nan_to_num(
    frangi(calibrated_image, sigmas=sigmas, black_ridges=False)
)
# When the output is nowhere positive, nothing is recovered
if not np.any(response > 0):
    return empty
```

**Step 2<!--n:label--> (hysteresis).** When the triangle level is not below the Otsu
level, the low level falls back to 0.3<!--n:literal in the quoted code--> of the high one.
The 0.6<!--n:literal in the quoted code--> px and 1.5<!--n:literal in the quoted code--> of Step 1<!--n:label--> and this 0.3<!--n:literal in the quoted code--> were set when the code was
written, not chosen by measurement.

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._recover_missed_ridges
try:
    # The high level from Otsu's method and the low level from the triangle method
    # Otsu's method returns the value that, splitting the values into two groups, makes the variance between the groups largest; the triangle method the value where the histogram lies farthest from the straight line joining its peak to the end of the distribution
    high = threshold_otsu(response)
    low = threshold_triangle(response)
except ValueError:
    # When a level cannot be set, nothing is recovered
    return empty
# When the low level is not below the high one, replace it by a fixed fraction of the high one
if not low < high:
    low = high * 0.3
# True for the connected regions above low that contain a pixel above high
candidate = apply_hysteresis_threshold(response, low, high)
```

**Step 3<!--n:label--> (remove the accepted pixels).** `~` is a negation, so
`~binary_image.astype(bool)` is the pixels not yet accepted as fiber.

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._recover_missed_ridges
# The candidates not yet accepted as fiber
outside = candidate & ~binary_image.astype(bool)
if not outside.any():
    return empty
# Split into components (as in §2.2)
n_labels, labels, boxes, _ = cv2.connectedComponentsWithStats(
    outside.astype(np.uint8), connectivity=8)
```

**Step 4<!--n:label--> (select by length).** The empty margin added to the crop is
1<!--n:literal in the quoted code--> pixel wide, and the thinning is `skimage.morphology.thin`.

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter._recover_missed_ridges
keep = []
for label in range(1, n_labels):
    # The left column, top row, width and height of the bounding box
    x, y, w, h = boxes[label, :4]
    # This component's pixels inside the box, with an empty margin
    component = np.pad(labels[y:y + h, x:x + w] == label, 1)
    # thin shaves the component layer by layer from outside until it is a line one pixel wide (§3.2)
    # Keep it when the length of its thinned skeleton, in nm, is at least ridge_min_length_nm
    if _skeleton_path_length_px(thin(component)) * nm_per_px >= self.ridge_min_length_nm:
        keep.append(label)
if not keep:
    return empty
# Make true the pixels whose label is in keep (np.isin is true where a pixel's label is one of keep)
recovered = np.isin(labels, keep)
# If the pixels were resampled, map back onto the scan's rows, less the accepted pixels
if resampled:
    recovered = _from_square_pixels(recovered, rows, pixel_aspect) & ~original_binary
return recovered
```

The length of step 4<!--n:label-->, `_skeleton_path_length_px`, has 3<!--n:count--> parts.

First the skeleton is split into 8<!--n:literal in the quoted code-->-connected pieces (`ndi_label(...)`, that is
`scipy.ndimage.label` with a 3<!--n:literal in the quoted code-->×3<!--n:literal in the quoted code--> `structure`), and a graph is built for each
piece: the skeleton pixels are its nodes, and neighbouring pixels are joined by
edges. Only the 4<!--n:literal in the quoted code--> directions right, down, down-right and down-left are
looked at from each pixel, but every edge found is entered both ways
(`np.concatenate([r, c])` and `np.concatenate([c, r])`), so all 8<!--n:literal in the quoted code--> neighbours
end up joined. An edge weighs `np.hypot(dy, dx)`: 1<!--n:definition--> between orthogonal
neighbours and $\sqrt{2}$ between diagonal ones. A piece of a single pixel is skipped.

```python
# source: afm_nanofiber_analyzer/segmenter.py::_skeleton_path_length_px
s = np.asarray(skeleton, dtype=bool)
# Split into connected pieces, diagonal neighbours included (a structure all true over 3×3); ndi_label returns each pixel's label and the number of pieces
labels, n_pieces = ndi_label(s, structure=np.ones((3, 3), dtype=bool))
longest = 0.0
for piece in range(1, n_pieces + 1):
    ys, xs = np.nonzero(labels == piece)
    # Skip a piece of a single pixel
    if ys.size < 2:
        continue
    # The node number of every pixel (negative outside this piece)
    index = np.full(s.shape, -1, dtype=np.int64)
    index[ys, xs] = np.arange(ys.size)
    rows, cols, weights = [], [], []
    # Join a pixel to its right, lower, lower-right and lower-left neighbour when that is in the piece
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        y2, x2 = ys + dy, xs + dx
        inside = (y2 < s.shape[0]) & (x2 >= 0) & (x2 < s.shape[1])
        j = np.full(ys.size, -1, dtype=np.int64)
        j[inside] = index[y2[inside], x2[inside]]
        joined = j >= 0
        rows.append(np.nonzero(joined)[0]); cols.append(j[joined])
        # An edge weighs the distance to the neighbour
        weights.append(np.full(int(joined.sum()), float(np.hypot(dy, dx))))
    r, c, w = np.concatenate(rows), np.concatenate(cols), np.concatenate(weights)
    # The graph, with every edge entered both ways. csr_matrix is a sparse matrix (one that records only the elements holding a value); the value in row i, column j is the weight of the edge joining nodes i and j
    graph = csr_matrix((np.concatenate([w, w]), (np.concatenate([r, c]), np.concatenate([c, r]))),
                       shape=(ys.size, ys.size))
```

Next the longest path is found by 2<!--n:count--> shortest-path sweeps
(`scipy.sparse.csgraph.dijkstra`). The first sweeps from node 0<!--n:literal in the quoted code--> and calls the
farthest node `start`. The second sweeps from `start`, and from the node
farthest from it follows `previous` (the node before each node) back to
`start`; the nodes passed are the path `path`. The edge weights serve only to
choose this path.

```python
# source: afm_nanofiber_analyzer/segmenter.py::_skeleton_path_length_px
    # dijkstra (Dijkstra's algorithm) returns, for every node, the length of the path from the given node with the smallest sum of edge weights
    # First sweep: the node farthest from the first node
    start = int(np.argmax(dijkstra(graph, indices=0)))
    # Second sweep: the distances from start, and the node before each node (with return_predecessors, it also returns the node before each node on its shortest path)
    distance, previous = dijkstra(graph, indices=start, return_predecessors=True)
    # Follow back from the farthest node to start
    node = int(np.argmax(distance))
    path = [node]
    while node != start:
        node = int(previous[node])
        path.append(node)
```

Last, the length along the path is counted with the weights given in step 4<!--n:label-->:

$$
L = w_{\text{o}} \, n_{\text{o}} + w_{\text{d}} \, n_{\text{d}} + w_{\text{c}} \, n_{\text{c}}
$$

`steps` holds the coordinate differences of neighbouring pixels of the path (the
row and column move of each step), and a step that moves in both row and column
(`np.abs(steps).sum(axis=1) == 2`) is a diagonal one. $n_{\text{o}}$ is the
number of orthogonal steps (`int((~diagonal).sum())`), $n_{\text{d}}$ the number
of diagonal steps (`int(diagonal.sum())`) and $n_{\text{c}}$ the number of
steps whose direction differs from the one before (`turns`). The weights are
$w_{\text{o}}$ = `_LENGTH_WEIGHT_ORTHOGONAL`, $w_{\text{d}}$ =
`_LENGTH_WEIGHT_DIAGONAL` and $w_{\text{c}}$ = `_LENGTH_WEIGHT_CORNER`;
$w_{\text{c}}$ is negative, so every change of direction shortens the length.
When there are several pieces, the length of the longest is returned.

```python
# source: afm_nanofiber_analyzer/segmenter.py::_skeleton_path_length_px
    # The row and column move of each step along the path
    steps = np.diff(np.column_stack([ys[path], xs[path]]), axis=0)
    # A step that moves in both row and column is diagonal
    diagonal = np.abs(steps).sum(axis=1) == 2
    # The number of steps whose direction differs from the one before
    turns = int(np.any(steps[1:] != steps[:-1], axis=1).sum())
    # L of the formula
    length = (_LENGTH_WEIGHT_ORTHOGONAL * int((~diagonal).sum())
              + _LENGTH_WEIGHT_DIAGONAL * int(diagonal.sum())
              + _LENGTH_WEIGHT_CORNER * turns)
    # With several pieces, return the length of the longest
    longest = max(longest, length)
return longest
```

### 2.7 Fill gaps with a closing

Finally a closing is applied to the mask. A closing applies the maximum filter
(dilation) and then the minimum filter (erosion) to its result; it is the
opening of §1.5 in the opposite order. It is
`skimage.morphology.closing` with that function's default footprint, a
3<!--n:library default (skimage closing footprint)-->×3<!--n:library default (skimage closing footprint)--> pixel cross (the pixel and its neighbours above, below, left and right).

The dilation makes a pixel fiber when at least 1<!--n:count--> pixel of the window around
it is fiber. The erosion keeps a pixel fiber only when every pixel of the window
is fiber. The outer edge that the dilation added therefore has background
outside it and is eroded away again, while a pixel the dilation filled whose
neighbours above, below, left and right are all fiber now survives the erosion
(Figure 15<!--n:label-->, a to c). As a result, inside the image the pixels that stay
background are those where the cross-shaped window fits entirely in the
background; gaps and holes too narrow to hold it become fiber.

Not every pixel the dilation fills stays filled, however. A narrow crack across
a fiber is filled inside, but where it opens onto the fiber's edge the window
fits together with the background outside, and a small notch remains (the upper
window in Figure 15<!--n:label--> b). A 1<!--n:example-->-pixel break in a line 1<!--n:example--> pixel thick is closed
by the dilation and opened again by the erosion (Figure 15<!--n:label-->, d to f).

At the image border, `skimage.morphology.closing` reads the outside of the image
as the image mirrored at the border (that function's default `mode="reflect"`).
Seen on the image extended by its mirror image, the rule above holds at the
border too. When a single row or column of background pixels, 1<!--n:definition--> pixel wide, lies
between a fiber and the border, it is a narrow gap between the fiber and its
mirror image and is filled, so the fiber reaches the border; only the pixel at
each end of that row stays background, as at the mouths of a crack. With
2<!--n:definition--> or more rows of background between them, nothing changes at the border.

![How a closing fills gaps](images/binarize_closing.png)

Figure 15<!--n:label-->: a closing on 2<!--n:count--> synthetic masks. The top row is a band 5<!--n:example--> pixels
thick with a crack 1<!--n:example--> pixel wide and a hole of 1<!--n:example--> pixel, the bottom row a line
1<!--n:example--> pixel thick with a break of 1<!--n:example--> pixel. The last line of each panel title relates
it to the code of §2.7: a and d stand for recovered_union of `Segmenter.__call__`,
b and e are the first half (the dilation) inside `skimage.morphology.closing`, and
c and f its result, binarized_image. a, d: the mask and an example window
of the dilation; a pixel of the crack or the break has fiber in its window and
is made fiber. b, e: after the dilation (orange: the pixels it added), with
example windows of the erosion: a pixel stays when its window is all fiber
(green window) and is removed when its window holds background (magenta
window). c, f: after the erosion, which is the result of the closing. The inside
of the crack and the hole are filled (blue); both mouths of the crack and the
break in the line stay open. (Drawn by `scripts/make_doc_figures.py`, which
checks that `skimage.morphology.closing` equals the dilation followed by the
erosion and that every outcome the figure states holds.)

```python
# source: afm_nanofiber_analyzer/segmenter.py::Segmenter.__call__
# The OR of the mask up to §2.5 and the pixels recovered in §2.6
recovered_union = self.no_low_binary_image | self.ridge_recovered_image
# The closed mask is this stage's final result, handed to the next stage
# closing applies a closing, a dilation followed by an erosion. No window is given, so it uses the cross of the centre and its upper, lower, left and right neighbours
no_small_binary_image4 = closing(recovered_union).astype(bool)
image.binarized_image = no_small_binary_image4
```

Ridge recovery (§2.6) runs *before* the closing deliberately. A recovered
segment can end right next to an existing component; this way the closing
bridges it into that component rather than leaving it as a separate short
fiber.

---

## 3. Skeletonization

**Code:** `afm_nanofiber_analyzer/skeletonizer.py` (with `afm_nanofiber_analyzer/imp_tools.py` for the morphology).
**Reads:** `binarized_image`, `detection_image` (or `calibrated_image` when there is none; §1.4, Storing the result).
**Writes:** `skeleton_image` (the skeleton), `ep` (the map of endpoints), `bp` (the
map of branch points; §3.8 says how endpoints and branch points are told), and the skeleton split into connected components
(`label_image`, each pixel's component number; `nLabels`, the number of
components including the background; `data`, each component's bounding box and
pixel count; the output of `cv2.connectedComponentsWithStats`).

The goal is a one-pixel-wide line, the skeleton, per fiber. The difficulty is that
thinning is faithful to the *mask*, and the mask has defects — interior holes
(background regions enclosed by the mask), width bumps, low skirts at fiber
tips. Each defect becomes a branch or a loop on the skeleton, and because kink
detection (§4.1) cuts the skeleton at every branch point before tracing each
line, an artefact branch point does not merely add noise: it **splits a
real fiber into fragments**. Most of this stage exists to remove artefacts that
would cause that split.

`Skeletonizer.__call__` runs the following, in order. Like segmentation, it
reads its heights from `detection_image` (§1.4, Storing the result).

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::Skeletonizer.__call__
# Heights are read from detection_image (§1.4, Storing the result)
heights = getattr(image, "detection_image", None)
if heights is None:
    heights = image.calibrated_image
# §3.1: thin without letting the image border cut fibers (how thinning works is in §3.2)
init_skeleton_image = thin_ignoring_image_border(image.binarized_image)
# Omitted: keep the image size and the initial skeleton as attributes (get_close_eps reads the initial skeleton from that attribute)
...
# §3.3: split the branch points by height and prune the short branches from endpoints near low ones
self.set_low_bp_coor(heights, init_skeleton_image, self.bp_height)
self.get_close_eps()
nobranch_image = self.prune_branches(init_skeleton_image)
# Omitted: keep the intermediate result
...
# End of §3.3: thin again so the pruned places are one pixel wide
# skeletonize turns the components into lines one pixel wide by rules other than thin's (the difference is in §3.3)
nobranch_skeleton_image = skeletonize(nobranch_image).astype(np.uint8)
# Omitted: keep the intermediate result
...
# §3.4: collapse the false loops
cleaned_skeleton_image = collapse_skeleton_loops(
    nobranch_skeleton_image, self.max_loop_area, heights
)
# §3.5: prune the short spurs
cleaned_skeleton_image = prune_short_spurs(
    cleaned_skeleton_image, self.spur_length
)
# §3.6: trim the hooks at the ends of the lines
cleaned_skeleton_image = prune_terminal_hooks(
    cleaned_skeleton_image, heights
)
# §3.5 once more: prune the branches that trimming a hook has shortened (the reason is at the end of §3.6)
cleaned_skeleton_image = prune_short_spurs(
    cleaned_skeleton_image, self.spur_length
)
# Omitted: keep the intermediate result
...
# §3.7: remove the small components and the rings
nosmall_skeleton_image = self.remove_small_and_ring(cleaned_skeleton_image)
# Omitted: keep the intermediate result and split the final skeleton into connected components
...
# Store the final skeleton
image.skeleton_image = nosmall_skeleton_image
# Omitted: store the connected components
...
# §3.8: the maps of endpoints and branch points
image.ep = imp_tools.endPoints(nosmall_skeleton_image)
image.bp = imp_tools.branchedPoints(nosmall_skeleton_image)
```

The sections below follow this code in order; the comments name the section
that explains each line. The excerpts of §3.3, §3.4 and §3.6 read the heights
under the name `calibrated_image`. That is the name of the parameter in the
function that receives them; what they hold is the `heights` passed here
(`detection_image`, or `calibrated_image` when there is none).

### 3.1 The initial thinning — without letting the image border cut fibers

The initial skeleton comes from `thin_ignoring_image_border`. The code runs in
this order:

1. If the pad width `pad` (`DEFAULT_BORDER_PAD` = 12<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_BORDER_PAD--> px; a fixed value, not a
   parameter the user changes) is 0<!--n:literal in the quoted code--> or less, thin the mask as it is and
   return the result.
2. Pad the image by repeating its outermost pixel values `pad` pixels outward
   (`np.pad` with `mode='edge'`), thin it, crop the padding off again, and call
   the result `padded`.
3. Find each connected component that has no skeleton in `padded`. Thin those
   components as they are, without padding, call the result `plain`, and give
   only those components the `plain` result. Everything else keeps the
   `padded` result. Thinning decides each pixel from its 3<!--n:definition-->×3<!--n:definition--> neighbourhood.
   The neighbourhood of a component's pixel holds only pixels of the same
   component and background, never a pixel of another component (one there
   would make the two the same 8<!--n:definition-->-connected component), so these
   components get the same lines as when the whole mask is thinned without
   padding.

**Why pad the image.** `skimage.morphology.thin` treats everything outside the
image as background (§3.2), so it thins a fiber cut off by the image edge as a
fiber that ends there. The thinned line runs through the middle of the shape,
so at an end it bends to follow the shape of the end: at an obliquely cut end it
bends toward a corner (`plain` in Figure 16<!--n:label-->). The fiber actually continues outside
the image, so this bend is not a real kink. Repeating the edge pixel values
outward makes the fiber continue past the edge, and the line then reaches the
edge without bending (`padded` in Figure 16<!--n:label-->).

![Thinning a fiber that crosses the image at an angle](images/thin_border_oblique.png)

Figure 16<!--n:label-->: a synthetic height image of a fiber that crosses the whole image at an
angle and leaves through the top and the bottom edge (the whole image is shown;
the blue line is the image edge). From the left: the height and the mask edge
("height and mask edge"), the result thinned without padding (`plain`), and the
result thinned with padding (`padded`). Green is the mask edge, red the
skeleton. For illustration, the mask in this figure is the pixels higher than
half the fiber height (the real binarization uses the thresholds of §2). In
`plain` both ends of the line bend toward a corner
of the cut (the left corner at the top, the right corner at the bottom); in
`padded` both run straight along the crest to the edge. Drawn by
`scripts/make_doc_figures.py` with the same computation as
`thin_ignoring_image_border`.

**The side effect of padding.** A narrow fiber lying along the image edge
(left in panel a of Figure 17<!--n:label-->) gets thicker outward when the edge pixels are
repeated. The thinned line runs through the middle of the thickened blob, so it
lands outside the original image, in the padding (panel b). Cropping the
padding off removes that line (panel c).

**What the restoring step does.** The last step returns only a component whose line disappeared like
this to the result thinned without padding (`plain`) (panel d). It restores
per component rather than the whole image so that a fiber crossing the edge
keeps the padded result (`padded`). This way the line of a fiber crossing the
edge does not bend, and the line of a fiber along the edge does not disappear.

**When it does not restore.** A blob along the edge thick enough to keep a line
after padding is not restored. Its line then differs in shape from the
unpadded one, and the difference may reach farther from the edge than the
padding width. On the bundled scans the skeleton beyond the padding width was
the same with and without padding ([Evaluation on particular data](validation.md)
§3.1).

![Thinning a fiber along the image edge and a fiber crossing it](images/thin_border_along_edge.png)

Figure 17<!--n:label-->: a synthetic height image of a narrow fiber lying along the top edge
(left) and a fiber crossing it (right); only the top of the image is shown, and
the image edge (blue) is at the same height in all four panels. The lines of each panel title after its name are the code and the
variables of `thin_ignoring_image_border` that make the panel (b and c are step
2<!--n:label-->, d is step 3<!--n:label-->). Panel a is the
image before padding. Panel b is the padded image, with its top padding,
thinned before the padding is cropped off; the dashed line is the original image
edge. The padding looks like a uniform grey rectangle because the top row of the
original image (the upper flank of the fiber along the edge, of medium height) is
repeated upward unchanged; the figure pads the height image in the same way as
the mask. The line of the fiber along the edge lies in the padding. The line of
the crossing fiber shortens a little at the outer end of the padding, as
thinning does at any end. Panel c is
the result with the padding cropped off (`padded`): that line is gone. Panel d
is what `thin_ignoring_image_border` returns: only the fiber along the edge is
back to `plain`, and the crossing fiber keeps the straight `padded` line.
Green is the mask edge, red the skeleton. As in Figure 16<!--n:label-->, the mask is the
pixels higher than half the fiber height, for illustration.

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::thin_ignoring_image_border
# Make the mask plain fiber or background
mask = (np.asarray(binary_image) > 0).astype(np.uint8)
# Step 1: with no padding, thin the mask as it is and stop
# thin shaves the components layer by layer from outside until they are lines one pixel wide (§3.2)
if pad <= 0:
    return thin(mask).astype(np.uint8)
# Step 2: repeat the border pixels outwards, thin, then cut the padding off
extended = np.pad(mask, pad, mode='edge')
padded = thin(extended).astype(np.uint8)[pad:-pad, pad:-pad]
# Step 3: count, for each component of the mask, the skeleton pixels left in padded
# connectedComponents numbers the pixels connected, diagonal neighbours included, and returns the number of labels (the background gets one too and is counted) and each pixel's label
# np.bincount counts the occurrences of each label; with minlength, a label with none is listed with a count of zero
n_labels, labels = cv2.connectedComponents(mask)
padded_counts = np.bincount(labels[padded > 0], minlength=n_labels)
# The components left with no pixel (the background label aside)
lost = np.nonzero(padded_counts == 0)[0]
lost = lost[lost != 0]
# Thin only those components without padding, and put that result back. np.isin is true where a pixel's label is one of lost
if lost.size:
    in_lost = np.isin(labels, lost)
    plain = thin(np.where(in_lost, mask, 0).astype(np.uint8)).astype(np.uint8)
    padded = np.where(in_lost, plain, padded).astype(np.uint8)
return padded
```

### 3.2 How thinning works

Thinning turns the binarized mask into a line one pixel wide by **peeling the
mask from its boundary, one layer of pixels at a time**, until nothing more can
be removed. It sees only which pixels are fiber and which are background; the
heights are never read.

`skimage.morphology.thin` implements the parallel thinning of Guo and Hall
(1989<!--n:citation-->, *Comm. ACM* 32<!--n:citation-->(3<!--n:citation-->), 359–373<!--n:citation-->). A fiber pixel $P$ is judged from its eight
neighbours $x_1, \dots, x_8$, numbered counterclockwise from the east, with
$x_i = 1$ for fiber and $0$ for background:

![The numbers and compass directions of the neighbours of a pixel P](images/thin_neighbours.png)

$P$ is deleted when all three of the following conditions hold (indices wrap,
so $x_9 = x_1$).

**G1 — deleting $P$ leaves the connectivity unchanged.**

$$
X_H(P) = \sum_{k=1}^{4} b_k = 1, \qquad
b_k = \begin{cases}
1 & x_{2k-1} = 0 \text{ and } (x_{2k} = 1 \text{ or } x_{2k+1} = 1) \\
0 & \text{otherwise}
\end{cases}
$$

$X_H$ counts the separate runs of fiber among the neighbours. With exactly one
run, the neighbours stay connected to each other without $P$, so removing it
neither splits a component nor changes its number of holes. A pixel with no
background edge neighbour has $X_H = 0$ and is never deleted, so only boundary
pixels go.

**G2 — $P$ is neither the end of a line nor the bottom of a notch.**

$$
2 \le \min(N_1, N_2) \le 3, \qquad
N_1 = \sum_{k=1}^{4} (x_{2k-1} \lor x_{2k}), \qquad
N_2 = \sum_{k=1}^{4} (x_{2k} \lor x_{2k+1})
$$

$N_1$ and $N_2$ split the 8<!--n:definition--> neighbours into 4<!--n:count--> pairs of adjacent pixels and count
the pairs that hold a fiber pixel. $N_1$ uses the pairs (E, NE) (N, NW) (W, SW)
(S, SE); $N_2$ shifts the split by one pixel, (NE, N) (NW, W) (SW, S) (SE, E).
Roughly, they count the directions around $P$ that the fiber occupies.
The end pixel of a line has a single neighbour, so $\min(N_1, N_2) = 1$ and it
is kept; that is why a line that is already one pixel wide is not shortened.
The upper bound keeps a pixel whose only background neighbour is a single edge
neighbour, such as a fiber pixel just past the dead end of a one-pixel-wide
background groove that runs into the mask from its boundary.

**G3 — $P$ lies on the side being peeled.** The first sub-iteration requires
$\bigl((x_2 \lor x_3 \lor \lnot x_8) \land x_1\bigr) = 0$ and the second
$\bigl((x_6 \lor x_7 \lor \lnot x_4) \land x_5\bigr) = 0$, i.e. that the whole
bracketed expression be false. On a solid block, the first
removes the top row and the right column, and the second the left column and
the bottom row.

Every pixel of a sub-iteration is judged on the image as it stood at the start
of that sub-iteration, so its deletions happen in parallel. The two
sub-iterations alternate until a full iteration removes nothing. The judgement
uses a precomputed table that records "delete or keep" for each of the
256<!--x:2 ** 8--> possible neighbourhoods. Everything outside the image is treated as
background, so a fiber that leaves the scan is peeled at the
border as if it ended there (§3.1 pads the image to avoid this).

![Which pixels the first half of a thinning pass removes, and why the others stay](images/thin_conditions.png)

Figure 18<!--n:label-->: the verdict on every pixel of a synthetic mask in 1<!--n:count--> pass of thinning
by `skimage.morphology.thin`. A pass is split into a first and a second half
(the 2<!--n:count--> sub-iterations of §3.2). The last line of each panel title names the code that does the step (the
function, the functions it calls, and the variable that holds its result).
a: the flow of the test. Every fiber pixel P answers 3<!--n:count--> questions in turn from
the 3<!--n:definition-->×3<!--n:definition--> pixels around it: it is removed when every answer is yes, and kept at
the first no. Questions 1<!--n:label--> to 3<!--n:label--> are the conditions G1 to G3 of §3.2. Each half
removes the edges on one side only, because removing both sides at once would
erase a line 2<!--n:example--> px wide entirely. b: the first half. The colour of a pixel is
the first question it answers no: magenta is removed, orange is kept by question
1<!--n:label-->, purple by question 2<!--n:label--> and teal by question 3<!--n:label-->. Grey-blue is an inside pixel with
no background above, below, left or right; it has $X_H = 0$ and is kept by
question 1<!--n:label-->. The top and right edges are removed, and the left and bottom
edges are kept by question 3<!--n:label-->. The middle of the line 1<!--n:example--> px wide is kept by
question 1<!--n:label-->; the end of the line and the bottom of the notch by question 2<!--n:label-->.
c–g: the pixel P outlined in b and the 3<!--n:definition-->×3<!--n:definition--> pixels around it (grey: fiber),
enlarged. c: the top edge answers yes to all 3<!--n:count--> questions and is removed. d: in
the middle of the line, the fiber around P is in 2<!--n:count--> pieces, left and right
($X_H = 2$); removing it would split the line. e: the end of the line has only
1<!--n:count--> fiber neighbour ($\min(N_1, N_2) = 1$); removing it would shorten the line.
f: at the bottom of the notch, 7<!--n:count--> of the 8<!--n:count--> neighbours are fiber
($\min(N_1, N_2) = 4$); removing it would deepen the notch. g: the bottom edge
answers yes to questions 1<!--n:label--> and 2<!--n:label--> but is not on the edge the first half
removes (question 3<!--n:label-->). h: the second half, after the pixels removed in b
(magenta outlines): the left and bottom edges that question 3<!--n:label--> kept in b are
removed now. i: the final result, with the passes repeated until nothing
changes; this mask stops after 2<!--n:count--> passes. What is left (black, over the mask
in grey) is 1<!--n:count--> connected line 1<!--n:example--> px wide. The end of the line is kept, and the line
runs along the middle row of the band, 1<!--n:example--> px lower only beside the notch.
(Figure: `scripts/make_doc_figures.py`, checking that the verdicts
of the formulas equal the tables of `skimage.morphology.thin` for all
256<!--x:2 ** 8--> neighbourhoods, that the pixels the formulas remove in each half are
those the tables remove, that the two halves give `skimage.morphology.thin`
stopped after 1<!--n:count--> iteration, that the enlarged examples and the edges behave
as the figure states, that removing both sides at once erases a line
2<!--n:example--> px wide, and that the final result has the properties stated for i.)

On a 5<!--n:example-->-pixel-wide band with a one-pixel hole and a 2<!--n:example-->-pixel bump on its upper
edge, `skimage.morphology.thin` peels the mask as Figure 19<!--n:label--> shows.

![Thinning a band with a hole and a bump](images/thin_example.png)

Figure 19<!--n:label-->: `skimage.morphology.thin` on a synthetic mask, stopped after each
iteration. Light grey is the mask, blue the
pixels still there, and a magenta outline a pixel peeled in that iteration.
a: the mask. b and c: each iteration peels one layer from the top and bottom
edges of the band and from both its ends. The tip of the bump and the pixels
above, below, left and right of the hole are never peeled. d: iteration 3<!--n:label-->
peels the one pixel left below and to the right of the hole, and iteration 4<!--n:label-->
removes nothing, so this is the skeleton. Its labels name the four properties
listed below and the sections that deal with them. (Figure:
`scripts/make_doc_figures.py`.)

The example shows the four properties of thinning that the rest of this stage
deals with:

- **The line runs midway.** Both sides are peeled one layer per iteration, so
  the line ends up midway between the two mask boundaries: on the middle row
  of the 5<!--n:example-->-pixel band. When this page says "medial axis", it means this
  line (the line midway between the mask's two boundaries), not the
  "centerline" that §4.2 places from the height. It is not the same
  as the exact medial-axis transform (`skimage.morphology.medial_axis`, not used
  here).
- **Topology is kept exactly.** Each component of the mask stays one
  component, and each hole becomes a closed loop around it (the diamond around
  the hole). §3.4 collapses such loops.
- **Every bump stays as a line.** Peeling from both sides of the bump meets in
  its middle, just as it does in the fiber itself, so the bump on the upper edge
  leaves a short line sticking out of a branch point. §3.3 and §3.5 remove
  these.
- **An end with width shortens; the end of a line one pixel wide does not.** The band shortens at each end
  until its tip is one pixel wide, and from then on G2 keeps it. A tip with a
  low, wide skirt is thinned into the skirt instead (§3.6).

Everything that uses height is added after thinning: the branch pruning of
§3.3, the loop guard of §3.4, the hook trimming of §3.6, and the centerline of
§4.2.

### 3.3 Height-gated branch pruning

This step decides whether to prune a branch by the height of its branch point.
Height is also used by the loop height guard of §3.4 and the hook pruning of
§3.6, but this is the only step that classifies branch points by height.

`set_low_bp_coor` splits the skeleton's branch points into **low** and **high**
by comparing the calibrated height against `bp_height` (default 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.bp_height--> nm). In
§3.3–§3.5 a **branch** is the line from an endpoint to a branch point. A branch
is pruned below only when its walk reaches a
low branch point or dead-ends;
meeting a high branch point keeps it.

The split is meant to keep the branches that meet a crossing. Where two fibers cross,
one lies on the other and their heights add up, so the branch point there stands
higher than either fiber. Whether the split works therefore depends on how high
the fibers are: when they are well below `bp_height`, every branch point,
crossings included, is low, and the split does nothing. Also, the spur pruning
of §3.5 removes spurs up to `spur_length` (default 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spur_length--> px) whatever their
height, and the branches this step looks at are also at most `branch_length`
(default 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.branch_length--> px) long, so a branch kept here because it meets a high branch
point can still be removed in §3.5. On the three bundled scans, at the default
settings, treating every branch point as low leaves the final skeleton
unchanged: the split by height does not show in the result
([Evaluation on particular data](validation.md) §3.2).

What changes the final skeleton at the default settings is the pruning of short
branches near low branch points. Without this step, lines run on past a fiber's end
onto ground lower than the fiber, ends curl into hooks, and short branches remain at
branch points. Most of the branches this step removes are removed again by the spur
pruning of §3.5, so skipping it changes few pixels (Evaluation §3.2; with the
spur pruning switched off, this step makes a larger difference).

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::Skeletonizer.set_low_bp_coor
# The branch points of the initial skeleton
all_bps = imp_tools.branchedPoints(init_skeleton_image)
# Those lower than bp_height, and the others
low_bp_coor = np.where(all_bps & (calibrated_image < bp_height))
high_bp_coor = np.where(all_bps & (calibrated_image >= bp_height))
```

`get_close_eps` then finds endpoints within `branch_length` px (default 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.branch_length-->) of
a low branch point — only those can plausibly be short spurious branches.

"Within" means inside a square about $2k$ pixels on a side centred on each low
branch point (about $k$ pixels up, down, left and right; $k$ = `branch_length`).
The code builds it by applying `scipy.ndimage.maximum_filter` (a filter taking
the largest value in a $2k$-pixel square) to the map of low branch points:

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::Skeletonizer.get_close_eps
# The endpoints of the initial skeleton
all_eps_image = imp_tools.endPoints(self._init_skeleton_image)
# Mark the low branch points
_low_bps_image = np.zeros_like(self._init_skeleton_image, dtype=np.uint8)
_low_bps_image[self._coor_low_bps] = 1
# Widen each mark to a square of side twice branch_length
# maximum_filter sets each pixel to the largest value in the square of side size around it (outside the image counts as cval)
k = self.branch_length
dilated_low_bps = maximum_filter(
    _low_bps_image.astype(float), size=2 * k, mode='constant', cval=0, origin=0
)
# Only the endpoints inside it are where the walks start
close_eps = all_eps_image & (dilated_low_bps > 0).astype(np.uint8)
self._coor_close_eps = np.where(close_eps)
```

`track_branches` walks the skeleton from each such endpoint, up to
`branch_length` steps. The branch is **pruned** if the walk reaches a low branch
point, or dead-ends without reaching any branch point (an isolated short
fragment). It is **kept** if the walk touches a high branch point or exhausts
the step budget, because neither confirms a short low branch.

![Branch pruning decided by branch-point height](images/skeleton_branch_pruning.png)

Figure 20<!--n:label-->: a synthetic height image in which 2<!--n:count--> fibers 6<!--n:example--> nm high cross, a low
ridge 2<!--n:example--> nm high grows a short way out of the horizontal fiber, and a short fragment
lies near it (part of the image, enlarged; grey is height, blue the skeleton).
The last lines of each panel title name the methods of `Skeletonizer` that do
the step and the variables that hold their results.
Heights add up at the crossing, so the branch points there are higher than
`bp_height` (default 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.bp_height--> nm). a: the branch points split by height. Orange is a
low branch point and green a high one; the dashed orange square is the range
around the low branch point in which endpoints are searched for. b: the walks
from the endpoints inside that range (arrows) and how each ends. The walk from
the end of the low ridge reaches the low branch point, and the walk along the
fragment dead-ends before any branch point, so both branches are pruned (magenta).
The walk from the end of the fiber that continues a short way past the crossing
touches a high branch point, so that branch is kept. c: the pruned branches
subtracted and the result re-thinned with `skimage.morphology.skeletonize`;
magenta outlines mark the pruned pixels. At the root of the low ridge, the line
of the horizontal fiber runs one row higher for a few pixels. That shape comes
from the initial thinning (§3.1) and is the same before pruning. (Drawn by
`scripts/make_doc_figures.py` with the real `Skeletonizer` at the default
settings.)

The dead-end test and both branch-point tests look at the 3<!--n:definition-->×3<!--n:definition-->
neighbourhood of the current pixel. The walk dead-ends when no pixel there (pixels
outside the image are not looked at) is a skeleton pixel it has not yet visited:

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::Skeletonizer.track_branches
# Whether mask is set in the three-by-three neighbourhood of the current pixel
def touches(mask: np.ndarray, row: int, col: int) -> bool:
    return bool(mask[max(0, row - 1): row + 2, max(0, col - 1): col + 2].any())
# The walks start at the endpoints get_close_eps chose (x is the row index, y the column index)
starts_x, starts_y = self._coor_close_eps
bl = self.branch_length
for start_x, start_y in zip(starts_x, starts_y):
    # Endpoints near the image border are not examined
    if not (bl <= start_x <= height - bl and bl <= start_y <= width - bl):
        continue
    x, y = int(start_x), int(start_y)
    xtrack = [x]
    ytrack = [y]
    # Each endpoint keeps its own record of the pixels already walked
    visited = {(x, y)}
    # Walk at most branch_length steps
    for _ in range(bl):
        # The neighbouring skeleton pixels not walked yet
        next_pixels = [
            (x + dx, y + dy)
            for dx in (-1, 0, 1) for dy in (-1, 0, 1)
            if (dx, dy) != (0, 0)
            and 0 <= x + dx < height and 0 <= y + dy < width
            and skeleton[x + dx, y + dy]
            and (x + dx, y + dy) not in visited
        ]
        # A dead end: prune
        if not next_pixels:
            branches_coor_x += xtrack
            branches_coor_y += ytrack
            break
        # Touching a low branch point: prune
        if touches(image_low_bps, x, y):
            branches_coor_x += xtrack
            branches_coor_y += ytrack
            break
        # Touching a high branch point: keep
        if touches(image_high_bps, x, y):
            break
        # Step to the next pixel (the first one, when there are several)
        x, y = next_pixels[0]
        visited.add((x, y))
        xtrack.append(x)
        ytrack.append(y)
```

Each endpoint's walk keeps its own record of visited pixels, so the result
is the same whichever endpoint is processed first.

Endpoints near the scan border are skipped: those in the outermost
`branch_length` rows or columns at the top and left, and in the outermost
`branch_length` − 1<!--n:offset in a count derived from the condition--> at the bottom and right (the code's condition
for rows is `bl <= start_x <= height - bl`; columns follow a condition of the
same form). A branch ending
that close to the edge can be a fiber leaving the field of view, and skipping it
keeps such a fiber from being taken for a short branch to be pruned.

`prune_branches` subtracts the pixels of the branches chosen for pruning from
the skeleton:

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::Skeletonizer.prune_branches
# The map of the pixels track_branches decided to prune
branches_image = self.calc_branches_image(init_skeleton_image)
# Subtract it from the skeleton
return init_skeleton_image - branches_image
```

`Skeletonizer.__call__` then re-thins the pruned skeleton with
`skimage.morphology.skeletonize` (by default for a 2<!--n:definition-->-D image, a look-up-table
thinning that scikit-image bases on the thinning of
Zhang and Suen, 1984<!--n:citation-->, *Comm. ACM* 27<!--n:citation-->(3<!--n:citation-->), 236–239<!--n:citation-->; its deletion rule is not
identical to the paper's conditions) to tidy the pruned
places back to one pixel wide. Everywhere else the skeleton is already one pixel
wide, but it is not guaranteed to stay unchanged: `skimage.morphology.skeletonize`
can delete a pixel that `skimage.morphology.thin` left on a corner of the line
and whose removal does not change how the line is connected. Such pixels can
therefore disappear away from the pruned places too. §3.4 uses it the same way. On a thick mask, though, it can
give a different result from `skimage.morphology.thin`, so the initial skeleton
always comes from `skimage.morphology.thin` (§3.1).

### 3.4 Collapse loop artefacts

A hole in the binary mask survives topology-preserving thinning (§3.2) as a
double path around it, which puts branch points on its ring. Later processing
cuts the skeleton at its branch points and traces each piece left as a separate
fiber (§4.1). One fiber with a hole is therefore split into the part before the
loop, the 2<!--n:count--> paths on either side of the loop, and the part after it: 1<!--n:count--> fiber is
counted as several short fibers, and the length of the looped stretch is
counted twice (Figure 21<!--n:label-->). To avoid this, `collapse_skeleton_loops` finds such
background regions **enclosed** by the skeleton and fills them.

![A loop splits one fiber into several](images/skeleton_loop_split.png)

Figure 21<!--n:label-->: part of `testdata/NDTOC250306.000.txt` holding
1<!--n:count--> fiber, background-corrected and binarized with the defaults, its mask thinned by
the real `Skeletonizer`. The left 2<!--n:count--> images of the top row are the corrected
height and the binarization mask with nothing drawn over them. The mask has a
hole inside the fiber, and in the height image that place does not look like a
dip below the fiber around it. a: with `max_loop_area` = 0<!--n:example-->, which keeps the loop,
the skeleton (blue) is a double path around the hole, with 2<!--n:count--> branch points (black
boxes) at the ends of the loop. b: the skeleton of a, cut at its branch points
with `imp_tools.remove_bp` and `imp_tools.remove_Lcorner` and traced with
`imp_tools.tracking` as in §4.1, becomes 4<!--n:count--> separate fibers in this window (1<!--n:count--> colour
per fiber; magenta marks the pixels removed in the process). The 2<!--n:count--> fibers on
either side of the loop are the same stretch of the same fiber. c: at the
default settings the loop is collapsed, leaving 1<!--n:count--> line without branch points in
this window: 1<!--n:count--> fiber. a–c are drawn over the height in grey, with the mask edge
as a green line. (Drawn by `scripts/make_doc_figures.py`.)

The skeleton is connected including diagonals (8<!--n:definition-->-connected), so the background is
split into components connected only up, down, left and right (4<!--n:literal in the quoted code-->-connected).
If the background were connected diagonally too, then wherever the skeleton
takes a diagonal step the background inside and outside the line would touch at
a corner and join, and the inside of a loop could not be told from the outside.
Of the components so found, one whose bounding box avoids the image border is a
true hole. A hole of area up to `max_loop_area` (default 100<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.max_loop_area--> pixels) is filled
and the result re-thinned, merging the double path back into one line. The line
re-thinned here has already been through `skimage.morphology.skeletonize` at the
end of §3.3, so no pixel is left that this thinning can delete, and skeleton
pixels far from the filled loops keep their coordinates, and features looked up by pixel
coordinate, such as kinks and endpoints, do not change there.

![Why the background is connected only up, down, left and right](images/skeleton_loop_connectivity.png)

Figure 22<!--n:label-->: the background around a diamond-shaped ring made only of diagonal steps
(blue), split in 2<!--n:count--> ways. a: connected only up, down, left and right
(4<!--n:definition-->-connected, as `collapse_skeleton_loops` splits it), the inside of the ring (cyan)
is a component separate from the outside (grey). b: connected diagonally too
(8<!--n:definition-->-connected), an inside pixel and an outside pixel touch at a corner between
2<!--n:count--> skeleton pixels, as the 2<!--n:count--> pixels outlined in black do, and the inside and the
outside become 1<!--n:count--> component. (Drawn by `scripts/make_doc_figures.py` with the same
OpenCV labelling as `collapse_skeleton_loops`, only the connectivity changed.)

A **height guard** prevents this from fusing two fibers whose gap reaches down
near the background. A hole in the mask
is not made of substrate-level pixels only: a pixel well above the substrate is
still dropped when the local threshold (§2.1) finds it below the weighted mean of
its surroundings, so holes also open inside a fiber body or a crossing. Such a
loop artefact keeps an elevated interior (values on the bundled scans in
[Evaluation on particular data](validation.md) §3.3). The enclosure is filled
only when its median interior height is at least `DEFAULT_LOOP_HEIGHT_RATIO` =
0.3<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_LOOP_HEIGHT_RATIO--> of the surrounding ridge's median. Filling the wrong one would fuse two
fibers and fabricate a path down the middle of the groove between them.

The guard, however, stops only enclosures whose interior lies near the
background. When two distinct fibers touch twice and enclose a sliver, a sliver
small enough to be filled has an elevated interior, because the flanks of the
two fibers overlap, and the guard does not stop it. On synthetic scans of such
slivers every one that qualified was filled and the two fibers were joined into
one line; wider gaps enclosed more than `max_loop_area` and kept both fibers
([Evaluation on particular data](validation.md) §3.4). Whether the bundled scans
contain such slivers is reported in §3.3 there.

![Loops that are collapsed and a loop that is kept](images/skeleton_loop_collapse.png)

Figure 23<!--n:label-->: the skeleton `collapse_skeleton_loops` receives (top row) and its result
(bottom row), for 3<!--n:count--> synthetic height images run through `Skeletonizer` at the
default settings. Green is the mask edge, blue the skeleton, cyan the enclosure
the function examines (at most `max_loop_area` = 100<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.max_loop_area--> pixels and not touching
the image border), and yellow the surrounding ridge it is compared with (`ring`).
The box gives the 2<!--n:count--> medians compared and their ratio. A: a hole punched in the
mask of 1<!--n:count--> wide fiber, standing in for pixels the local threshold drops. The
hole is punched on the crest of the fiber and the skeleton goes around it on the
flanks either side, so the median height of the surrounding ridge is lower than
that of the inside. The inside stays high, so the hole is filled and the double path becomes 1<!--n:count--> line
again. B: the region enclosed by 2<!--n:count--> thin fibers (cross-section standard deviation
0.8<!--n:example--> px) that cross twice. The inside lies near the background and the ratio is
below `DEFAULT_LOOP_HEIGHT_RATIO` = 0.3<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_LOOP_HEIGHT_RATIO-->, so it is not filled. C: 2<!--n:count--> fibers that part and
rejoin around a narrow gap. The flanks of the 2<!--n:count--> fibers overlap, so the inside is
high too, the ratio is 0.3<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_LOOP_HEIGHT_RATIO--> or more, the gap is filled, and the 2<!--n:count--> fibers are
joined into 1<!--n:count--> line down the gap. As stated above, the height guard does not stop
this case. (Drawn by `scripts/make_doc_figures.py`.)

The ring is the skeleton within a 5<!--n:literal in the quoted code-->×5<!--n:literal in the quoted code--> dilation of the hole, and both heights are
medians:

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::collapse_skeleton_loops
# Split the pixels off the skeleton into components joined up, down, left and right only
# connectedComponentsWithStats numbers the connected pixels and returns the number of labels (the zero pixels, here the skeleton, get one too and are counted), each pixel's label, a table with one row per label (left, top, width and height of the bounding box, and the pixel count), and the centroids
inv = (skel == 0).astype(np.uint8)
n_labels, labels, stats, _ = cv2.connectedComponentsWithStats(
    inv, connectivity=4
)
height, width = skel.shape
fill_labels = []
for i in range(1, n_labels):
    # The bounding box and the area
    x, y, cw, ch, area = stats[i]
    # Skip those larger than max_loop_area and those whose box touches the image border
    if not (area <= max_loop_area and x > 0 and y > 0
            and x + cw < width and y + ch < height):
        continue
    # The height check
    if calibrated_image is not None:
        # Cut out a small window around the hole
        x0, y0 = max(0, x - 2), max(0, y - 2)
        x1, y1 = min(width, x + cw + 2), min(height, y + ch + 2)
        hole_local = labels[y0:y1, x0:x1] == i
        # The surrounding ridge: the skeleton pixels inside the dilated hole. dilate makes a pixel true when its 5×5 window holds at least one hole pixel
        dilated = cv2.dilate(
            hole_local.astype(np.uint8), np.ones((5, 5), np.uint8)
        )
        ring = (dilated > 0) & ~hole_local & (skel[y0:y1, x0:x1] > 0)
        cal_local = calibrated_image[y0:y1, x0:x1]
        if ring.any():
            # The median height inside, and the median height of the ridge
            interior_h = float(np.median(cal_local[hole_local]))
            ridge_h = float(np.median(cal_local[ring]))
            # Do not fill when the inside is lower than min_height_ratio times the ridge
            if interior_h < min_height_ratio * ridge_h:
                continue
    fill_labels.append(i)
if not fill_labels:
    return skel
# Fill the chosen holes and thin again, turning the double path back into one line
# np.isin makes true the pixels of the chosen labels, and skeletonize thins the result (§3.3)
filled = (skel > 0) | np.isin(labels, fill_labels)
return skeletonize(filled).astype(np.uint8)
```

`min_height_ratio` in the code is an argument of `collapse_skeleton_loops`,
whose default is `DEFAULT_LOOP_HEIGHT_RATIO`. `Skeletonizer.__call__` does not
pass this argument, so the default is always used.

### 3.5 Prune short spurs

`prune_short_spurs` removes dead-end branches at most `spur_length` long
(default 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spur_length--> px) that start at an endpoint and reach a branch point.

Unlike §3.3 this is **purely geometric**, and that is the point. The branch
point at the root of a spur growing from the fiber body lies on the fiber, so it
sits at about fiber height. As §3.3 explains, whether a branch point's height
tells a crossing apart depends on the fiber heights, so a single height
threshold does not necessarily separate spurs from crossings on every image.
A length limit does, whatever the fiber height — a real fiber branch is rarely that
short (though what 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spur_length--> px amounts to in nm depends on the pixel
size, §5).

Isolated short segments with no branch point in reach are not handled here.
Such a segment is pruned by §3.3 when it meets that section's conditions, and
removed by §3.7 when its area is below `min_area`.

Branches whose endpoint lies within `border_margin` = 2<!--c:afm_nanofiber_analyzer/skeletonizer.py::prune_short_spurs(border_margin)--> px of the image border are
never pruned. As in §3.3, a branch ending at the border can be a fiber that
continues outside the view. For example, two fibers that touch just before
exiting the scan form a genuine junction, leaving a short branch out to the border.
Pruning that branch removes the junction, and the two remaining lines join into one
line.

The margin is narrower than §3.3's `branch_length` (default 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.branch_length--> px). A narrower
margin also prunes short spurs right next to the border; a wider one keeps short
branches running into it. The two margins were set separately, and there is no
reason for their values to differ; with
either set to the other's value, the test inputs changed by at most a few tens
of pixels in a band along the border ([Evaluation on particular data](validation.md)
§3.5).

The walk from the endpoint stops at the first of these:

- **It reaches a junction**: the branch walked so far is pruned (the junction itself
  is kept). A junction is a branch point that still has at least three skeleton
  neighbours (`_junction_degree`). As explained below, the step goes over the
  whole image repeatedly; the branch-point map is built at the start of each
  repetition (pass), so pruning a neighbouring spur within the same pass can leave a
  branch point on the map with only two neighbours; that is why they are counted
  again.
- **The path forks somewhere other than at a junction, or dead-ends**: nothing
  is pruned.
- **It has walked more than `spur_length`**: nothing is pruned.

![Pruning short spurs](images/skeleton_spur_pruning.png)

Figure 24<!--n:label-->: a synthetic mask (grey) of a fiber crossing the whole image with 3<!--n:count--> branches,
and its thinning (blue); the frame is the image edge. a: the walks from the
endpoints toward a junction. The short spur on the left reaches a junction
within `spur_length` (default 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spur_length--> px) and is pruned (magenta). The middle branch
walks past `spur_length` without reaching a junction and is kept. The branch at the
bottom right has its endpoint within `border_margin` = 2<!--c:afm_nanofiber_analyzer/skeletonizer.py::prune_short_spurs(border_margin)--> px of the image edge,
so it is not walked and is kept (as are the left and right endpoints of the
horizontal fiber). b: the result of `prune_short_spurs`; magenta outlines mark
the pruned pixels. The step does not use heights, so the mask is shown instead
of a height image. (Drawn by `scripts/make_doc_figures.py` with the real
`thin_ignoring_image_border` and `prune_short_spurs`.)

The whole pass repeats until no spur is removed:

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::prune_short_spurs
# Go over the whole image again until no spur is pruned
while True:
    # The branch-point map is made at the start of each pass
    bp = imp_tools.branchedPoints(skel).astype(bool)
    if not bp.any():
        return skel
    ep_mask = imp_tools.endPoints(skel).astype(bool) & (skel > 0)
    removed = False
    for sy, sx in zip(*np.where(ep_mask)):
        # Endpoints within border_margin of the image border are not examined
        if (sy < border_margin or sx < border_margin
                or sy >= height - border_margin
                or sx >= width - border_margin):
            continue
        path = [(int(sy), int(sx))]
        cy, cx = int(sy), int(sx)
        # Stop, without pruning, after walking past max_length (spur_length)
        while len(path) <= max_length:
            candidates = []
            hit_junction = False
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dy == 0 and dx == 0:
                        continue
                    ny, nx = cy + dy, cx + dx
                    if not (0 <= ny < height and 0 <= nx < width):
                        continue
                    # Ignore pixels off the skeleton and pixels already walked
                    if not skel[ny, nx] or (ny, nx) in path:
                        continue
                    # A branch point that still has three or more neighbours is a junction
                    if bp[ny, nx] and _junction_degree(skel, ny, nx) >= 3:
                        hit_junction = True
                    else:
                        candidates.append((ny, nx))
            # At a junction: prune the branch walked (the junction itself stays)
            if hit_junction:
                for py, px in path:
                    skel[py, px] = 0
                removed = True
                break
            # The path forks or ends: do not prune
            if len(candidates) != 1:
                break
            cy, cx = candidates[0]
            path.append((cy, cx))
    # Stop when this pass pruned nothing
    if not removed:
        return skel
```

### 3.6 Trim terminal hooks

`prune_terminal_hooks` handles a defect none of the three passes above can see.
When segmentation admits a low, widened "skirt" at a fiber tip, thinning
follows the mask's medial axis into the skirt and curls back along its
periphery, leaving a **junction-free hook**. Branch pruning needs a branch
point, spur pruning needs a junction, loop collapsing needs an enclosed hole —
the hook has none of them.

![A hook made by a low skirt at a fiber tip, and its trimming](images/terminal_hook.png)

Figure 25<!--n:label-->: a synthetic height image of a fiber with a low, widened skirt (the faint
round mound) above and to the right of its tip (the whole image is shown; the
blue line is the image edge). From the left: the
height and the mask edge ("height and mask edge"), the thinned result
("thinned"), and the result after `prune_terminal_hooks`. Green is the mask
edge, red the skeleton. For illustration, the mask in this figure is cut at a
low height so that it includes the skirt (the real binarization uses the
thresholds of §2). The thinned line turns into the skirt at the tip;
`prune_terminal_hooks` removes, of that turned part, only the pixels lower than
half the body height. The single diagonal pixel left at the end of the line in
the right panel lies on the high part of the fiber tip; it is more than half as
high as the body, so the trim stopped there. Drawn by `scripts/make_doc_figures.py` with the real
`thin_ignoring_image_border` and `prune_terminal_hooks`.

A hook is recognised by a direction reversal near an endpoint: an interior apex
angle below `DEFAULT_HOOK_APEX_ANGLE_DEG` = 120<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_APEX_ANGLE_DEG-->° within
`DEFAULT_HOOK_LENGTH` = 12<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_LENGTH--> px of the end (how this angle is measured is explained later in
this section). It is trimmed only where the
calibrated height has fallen below `DEFAULT_HOOK_HEIGHT_RATIO` = 0.5<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_HEIGHT_RATIO--> of the
adjacent fiber body's median height, so a bent end whose height stays at or
above that fraction of the body is not cut.

This 120<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_APEX_ANGLE_DEG-->° is the angle between vectors joining pixel points (how it
is measured is explained later in this section). A kink, by contrast, is judged
(§4.3) by whether the centerline's excess turning reaches
180<!--n:definition-->° − `kinkangle_deg` (`kinkangle_deg` defaults to 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->°, so by default
30<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg|180 - v-->°). The two are measured differently and
cannot be compared directly by size. Still, a reversal with an interior angle
below 120<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_APEX_ANGLE_DEG-->° turns the line by more than 60<!--x:180 - 120-->°, which is sharp enough to be
judged a kink. This step still does not remove real kinks, because how far it
cuts is decided by height, not by angle: it removes only the pixels that run on
from the endpoint below half the body height, and stops at the first pixel at or
above half. A sharp bend near an end therefore keeps the stretch beyond it, out to the
endpoint, as long as that stretch stays at the height of the fiber body.

An end where no reversal apex is found is inspected and left uncut, and the trim
is capped at the deepest apex found, so a straight faded end is never shortened.

Given a mask that includes the skirt, the hook is a correct medial axis of that
mask and cannot be told apart from the binary shape alone; the information
needed is the height. This step therefore applies the criterion "a line tracing a
fiber must lie on the height ridge" and trims only the pixels that have left
the ridge and become low.

![How the apex of a hook is found and how far it is trimmed](images/skeleton_hook_apex.png)

Figure 26<!--n:label-->: the steps `prune_terminal_hooks` takes on the hook of Figure 25<!--n:label-->. The last line of each panel
title is the code in `prune_terminal_hooks` that makes the panel's values, and
the names of the variables and constants behind the figure's quantities are
written below the legend. a: the path
walked from the endpoint (the tip of Figure 25<!--n:label-->, enlarged; grey is the height, blue the
skeleton). The interior angle at the apex (black box) is the angle between the vector to the
point 6<!--c:afm_nanofiber_analyzer/skeletonizer.py::_HOOK_DIRECTION_WINDOW--> steps further on and the vector back to the endpoint. Green boxes are the
body pixels, magenta boxes the pixels removed. b: the interior angle at each step $j$; the
deepest step with an angle below 120<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_APEX_ANGLE_DEG-->° is the apex. c: the height of each pixel on
the path. The trimming limit is half the median height of the body pixels; starting at the
endpoint, pixels are removed only while they stay below it (magenta), and trimming stops at the
first pixel above it. (Drawn by `scripts/make_doc_figures.py`, which checks that the pixels
removed are the ones the real `prune_terminal_hooks` removes.)

In the code the walk from each endpoint (`_walk_from_endpoint`) is followed for
up to 30<!--x:12 + 6 + 12--> px: 12<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_LENGTH--> px from the end in which the apex is searched, the
6<!--c:afm_nanofiber_analyzer/skeletonizer.py::_HOOK_DIRECTION_WINDOW--> steps beyond the apex that give its direction, and the 12<!--c:afm_nanofiber_analyzer/skeletonizer.py::_HOOK_BODY_WINDOW--> pixels the body
height is measured over. At walk index $j \le 12$, the apex angle is the angle between the
vector to the point 6<!--c:afm_nanofiber_analyzer/skeletonizer.py::_HOOK_DIRECTION_WINDOW--> steps further along ($j + 6$) and the vector back to the
endpoint; the deepest $j$ with an angle below 120<!--c:afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_APEX_ANGLE_DEG-->° is the apex. The body height
is the median over the 12<!--c:afm_nanofiber_analyzer/skeletonizer.py::_HOOK_BODY_WINDOW--> pixels after the apex (at least 4<!--n:literal in the quoted code--> are needed), and the
leading pixels are removed while their height stays below half of it, never past
the apex:

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::DEFAULT_HOOK_LENGTH, DEFAULT_HOOK_APEX_ANGLE_DEG, DEFAULT_HOOK_HEIGHT_RATIO, _HOOK_DIRECTION_WINDOW, _HOOK_BODY_WINDOW
DEFAULT_HOOK_LENGTH = 12
DEFAULT_HOOK_APEX_ANGLE_DEG = 120.0
DEFAULT_HOOK_HEIGHT_RATIO = 0.5
_HOOK_DIRECTION_WINDOW = 6
_HOOK_BODY_WINDOW = 12
```

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::prune_terminal_hooks
# The endpoint map, and the longest walk (the length searched for an apex, the steps to the direction point and the body pixels added together)
ep_mask = imp_tools.endPoints(skel).astype(bool) & (skel > 0)
walk_cap = max_hook_length + _HOOK_DIRECTION_WINDOW + _HOOK_BODY_WINDOW
# Examine the endpoints one at a time
for sy, sx in zip(*np.where(ep_mask)):
    # Omitted: skip endpoints near the image border and endpoints an earlier trim has erased
    ...
    # Walk the single path from the endpoint for at most walk_cap pixels
    path = _walk_from_endpoint(skel, int(sy), int(sx), walk_cap)
    n = len(path)
    py = np.array([p[0] for p in path], dtype=float)
    px = np.array([p[1] for p in path], dtype=float)
    # Find the apex: the deepest point within max_hook_length of the end whose interior angle is below the limit
    apex = -1
    for j in range(1, min(max_hook_length, n - _HOOK_DIRECTION_WINDOW - 1) + 1):
        # The vector towards the body (to the point _HOOK_DIRECTION_WINDOW steps on)
        body_y = py[j + _HOOK_DIRECTION_WINDOW] - py[j]
        body_x = px[j + _HOOK_DIRECTION_WINDOW] - px[j]
        # The vector back to the endpoint
        end_y = py[0] - py[j]
        end_x = px[0] - px[j]
        norm_body = float(np.hypot(body_y, body_x))
        norm_end = float(np.hypot(end_y, end_x))
        if norm_body == 0.0 or norm_end == 0.0:
            continue
        # The angle between the two vectors (the interior angle)
        cos_apex = (body_y * end_y + body_x * end_x) / (norm_body * norm_end)
        angle = float(np.degrees(np.arccos(np.clip(cos_apex, -1.0, 1.0))))
        if angle < max_apex_angle_deg:
            apex = j
    # An end without an apex is not trimmed
    if apex < 0:
        continue
    # The body pixels: those beyond the apex
    body_px = path[apex + 1: apex + 1 + _HOOK_BODY_WINDOW]
    # Too few body pixels: do not trim
    if len(body_px) < 4:
        continue
    # The body height: their median height
    body_median = float(np.median(
        [calibrated_image[p] for p in body_px]
    ))
    # The trimming limit: max_height_ratio times the body height
    threshold = max_height_ratio * body_median
    # Do not trim when the body height is not positive
    if threshold <= 0.0:
        continue
    # Count the pixels below the limit, from the endpoint on (stopping before the apex)
    run = 0
    while run < apex and calibrated_image[path[run]] < threshold:
        run += 1
    # Remove those pixels
    for i in range(run):
        skel[path[i]] = 0
```

`max_hook_length`, `max_apex_angle_deg` and `max_height_ratio` in the code are
parameters of `prune_terminal_hooks`, defaulting to `DEFAULT_HOOK_LENGTH`,
`DEFAULT_HOOK_APEX_ANGLE_DEG` and `DEFAULT_HOOK_HEIGHT_RATIO`.
`Skeletonizer.__call__` does not pass them, so these defaults are always used.

Trimming a hook shortens the branch it ends. When that branch reaches a junction and
is now no longer than `spur_length`, it is a spur that §3.5 would have pruned
had it been that short when §3.5 ran, so `Skeletonizer.__call__` runs
`prune_short_spurs` once more after this step.

### 3.7 Remove small and ring components

`remove_small_and_ring` drops components below `min_area` (default 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.min_area--> pixels) and
components with **no endpoints at all**. An endpoint-free component is a closed
ring, which no fiber tracing can traverse. A fiber that really is ring-shaped is
therefore removed here as well, and so are the sections of several fibers that
close around one cell of a mesh when nothing else of the skeleton remains
attached to them. The rings removed on the bundled scans are in
[Evaluation on particular data](validation.md) §3.7.

![Removing small components and rings](images/skeleton_small_and_ring.png)

Figure 27<!--n:label-->: 4<!--n:count--> thinned synthetic components (a) and the result of
`remove_small_and_ring` (b). Orange outlines mark endpoints (`imp_tools.endPoints`)
and magenta outlines the removed pixels. The fragment at the bottom left is
removed because it is smaller than `min_area` (default 10<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.min_area--> pixels), and the
closed ring in the middle because it has no endpoint at all. The ring on the
right is kept: its ring is closed, but its tail ends in an endpoint. The tail
is longer than `spur_length`, so the spur pruning of §3.5, which runs before
this step, leaves it. The line at the top is kept: it has endpoints and at
least `min_area` pixels. (Drawn by `scripts/make_doc_figures.py` with the real
`thin_ignoring_image_border` and `Skeletonizer.remove_small_and_ring`, which
checks that the whole `Skeletonizer`, given the mask as the height, leaves the
same skeleton.)

```python
# source: afm_nanofiber_analyzer/skeletonizer.py::Skeletonizer.remove_small_and_ring
returned_image = np.copy(skeleton_image)
# Split the skeleton into connected components
# connectedComponentsWithStats numbers the pixels connected, diagonal neighbours included (the default), and returns the number of labels (the background gets one too and is counted), each pixel's label, a table with one row per label (left, top, width and height of the bounding box, and the pixel count), and the centroids
nLabels, label_Images, data, center = cv2.connectedComponentsWithStats(returned_image)
# The components with no endpoint (closed rings): all labels but the background, less those that hold an endpoint
ep = imp_tools.endPoints(returned_image)
ring_frac_label = np.setdiff1d(np.arange(1, nLabels), label_Images[ep > 0])
# The components of fewer than min_area pixels
areas = np.array([data[i][4] for i in range(1, nLabels)])
small_labels = np.nonzero(areas < self.min_area)[0] + 1
# Remove the components of either kind: join the two lists of labels without repeats; np.isin is true where a pixel's label is in that list
remove_labels = np.union1d(small_labels, ring_frac_label)
if remove_labels.size > 0:
    returned_image[np.isin(label_Images, remove_labels)] = 0
return returned_image
```

### 3.8 Endpoints and branch points

`imp_tools.endPoints` and `imp_tools.branchedPoints` classify each skeleton
pixel by matching its 3<!--n:definition-->×3<!--n:definition--> neighbourhood against a fixed set of endpoint
and branch-point patterns. The
resulting `ep` and `bp` maps are stored in the bundle and are what downstream
tracing and the isolation test in `measure.isolated_fiber_flags` (whether a fiber
was measured over its whole length, without being cut by a crossing or the
image edge; used by GUI04, the window that measures and inspects fibers one
at a time) read.

A pattern is a 3<!--n:definition-->×3<!--n:definition--> table whose centre is the pixel being tested. A 1<!--n:definition--> in the
table is a skeleton pixel, a 0<!--n:definition--> a cell that must be background, and a 2<!--n:definition--> a cell that
may be either (`_to_cv2_hitmiss_kernel` converts the table to OpenCV's form).

- **Endpoint**: the pixels joined to the centre lie on one side only. One
  straight below with the rest background, its two diagonal neighbours allowed
  either way; one diagonally below and nothing else; these turned by 90<!--n:definition-->° steps; and an isolated pixel with no
  neighbour.
- **Branch point**: the line splits three or more ways, or pixels form a
  2<!--n:definition-->×2<!--n:definition--> block. Y and T shapes (each
  upright and diagonal, turned by 90<!--n:definition-->° steps), crosses (upright and
  diagonal), and a 2<!--n:definition-->×2<!--n:definition--> block.

![Endpoint and branch-point templates](images/skeleton_point_patterns.png)

Figure 28<!--n:label-->: top, the 3<!--n:definition-->×3<!--n:definition--> templates `imp_tools.endPoints` and `imp_tools.branchedPoints` match, named as the tables in
the code below. Blue is 1<!--n:definition--> (a skeleton pixel), white 0<!--n:definition--> (background), hatching
2<!--n:definition--> (either), and the thick frame the pixel being classified. A template marked
"×4<!--n:count-->" is used in all 4<!--n:count--> orientations, turned by 90<!--n:definition-->° steps. diagonal_tbranch is a
straight diagonal line from the top right to the bottom left with a branch at
right angles to the top left: a T tilted onto the diagonal. Bottom,
`imp_tools.endPoints` (orange) and `imp_tools.branchedPoints` (green) applied to a
thinned synthetic skeleton. The crossing on the left is not found as 1<!--n:count--> cross
but as 2<!--n:count--> branch points slightly apart. (Drawn by `scripts/make_doc_figures.py`;
the templates are read back from the kernels `_build_end_patterns` and
`_build_branch_patterns` build.)

```python
# source: afm_nanofiber_analyzer/imp_tools.py::_build_branch_patterns, _build_end_patterns
# Branch-point templates: the crosses (upright and diagonal)
vh_xbranch = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])
diagonal_xbranch = np.array([[1, 0, 1], [0, 1, 0], [1, 0, 1]])
# The Y shapes (upright and diagonal)
vh_ybranch = np.array([[1, 0, 1], [0, 1, 0], [2, 1, 2]])
diagonal_ybranch = np.array([[0, 1, 2], [1, 1, 2], [2, 2, 1]])
# The T shapes (upright and diagonal)
vh_tbranch = np.array([[0, 0, 0], [1, 1, 1], [0, 1, 0]])
diagonal_tbranch = np.array([[1, 0, 1], [0, 1, 0], [1, 0, 0]])
# The square block
square_branch = np.array([[2, 2, 2], [1, 1, 2], [1, 1, 2]])
patterns = []
# The Y and T shapes are used in all four orientations, turned by a right angle each
for rot_time in range(4):
    for branch_pattern in [vh_ybranch, diagonal_ybranch, vh_tbranch, diagonal_tbranch]:
        patterns.append(_to_cv2_hitmiss_kernel(np.rot90(branch_pattern, k=rot_time)))
# The crosses and the square are used unturned
for branch_pattern in [vh_xbranch, diagonal_xbranch, square_branch]:
    patterns.append(_to_cv2_hitmiss_kernel(branch_pattern))
return patterns
...
# Endpoint templates: continuing straight down, continuing diagonally down, and an isolated pixel
endpoint1 = np.array([[0, 0, 0], [0, 1, 0], [2, 1, 2]])
endpoint2 = np.array([[0, 0, 0], [0, 1, 0], [0, 0, 1]])
endpoint_single = np.array([[0, 0, 0], [0, 1, 0], [0, 0, 0]])
patterns = []
# All but the isolated pixel are used in all four orientations
for rot_time in range(4):
    for end_pattern in [endpoint1, endpoint2]:
        patterns.append(_to_cv2_hitmiss_kernel(np.rot90(end_pattern, k=rot_time)))
patterns.append(_to_cv2_hitmiss_kernel(endpoint_single))
return patterns
```

The table `_hitmiss_table` builds, described below, holds for every
arrangement of a neighbourhood the result of applying the templates above to a
pixel, computed in advance. Each entry is
exactly what `cv2.morphologyEx` returns for that arrangement, so the result is
the same as applying the templates directly.

Whether a pixel matches depends only on its 3<!--n:definition-->×3<!--n:definition--> neighbourhood, which can be
arranged in 512<!--x:2 ** 9--> ways. `_hitmiss_table` therefore lays all 512<!--x:2 ** 9--> arrangements
side by side, each in a cell 4<!--n:literal in the quoted code--> columns wide, matches the patterns against them
once, and records which arrangements match. Each pixel's neighbourhood is
numbered by correlating the image with `_NEIGHBOURHOOD_WEIGHTS`, which gives
cell $(r, c)$ the weight $2^{3r+c}$, and the pixel reads its answer from the
table under that number. The skeleton is padded by one background pixel first,
so a pixel on the image border is classified as if the scan ended there:

```python
# source: afm_nanofiber_analyzer/imp_tools.py::_hitmiss_table, _NEIGHBOURHOOD_WEIGHTS, _hitmiss_union, branchedPoints, endPoints
# _hitmiss_table: draw every possible neighbourhood as a three-by-three tile
codes = np.arange(512)
# Write the number of the arrangement in binary and put one bit in each cell of the three-by-three tile (the numbering _NEIGHBOURHOOD_WEIGHTS below uses; see the paragraph after the excerpt)
tiles = ((codes[:, None] >> np.arange(9)) & 1).astype(np.uint8).reshape(512, 3, 3)
# Put each tile in a cell, lay the cells side by side and add one background column on the left (where each tile lands: the paragraph after the excerpt)
cells = np.zeros((5, 512, 4), dtype=np.uint8)
cells[1:4, :, :3] = tiles.transpose(1, 0, 2)
canvas = np.pad(cells.reshape(5, 512 * 4), ((0, 0), (1, 0)))
# Match them against the templates once. MORPH_HITMISS of morphologyEx is the hit-or-miss transform: it makes true the pixels whose three-by-three neighbourhood matches the template wherever the template is not "either"
hits = np.zeros_like(canvas)
for p in patterns:
    hits |= cv2.morphologyEx(canvas, cv2.MORPH_HITMISS, p)
# The result at the centre of each tile makes the table. The templates are three by three, so one centred there covers that tile only and the background of the cell does not enter the result
return (hits[2, 2::4] > 0).astype(np.uint8)
...
# The weight given to each cell of the neighbourhood
_NEIGHBOURHOOD_WEIGHTS = (1 << np.arange(9)).reshape(3, 3).astype(np.float32)
...
# _hitmiss_union: surround the skeleton with background (the scan is taken to end at the image edge)
padded = np.pad(skel, pad_width=1, mode='constant', constant_values=0).astype(np.uint8)
foreground = (padded != 0).astype(np.float32)
# Number each pixel's neighbourhood: multiply each pixel of the neighbourhood by the weight in the same place and add them up (-1 keeps the output type that of the input)
codes = cv2.filter2D(foreground, -1, _NEIGHBOURHOOD_WEIGHTS)[1:-1, 1:-1]
# Read the result from the table by that number (np.ascontiguousarray only lays the array out contiguously in memory and leaves its values as they are)
return np.ascontiguousarray(table[codes.astype(np.uint16)])
...
# branchedPoints: classify with the branch-point templates
return _hitmiss_union(skel, _BRANCH_PATTERNS)
...
# endPoints: classify with the endpoint templates
return _hitmiss_union(skel, _END_PATTERNS)
```

`_hitmiss_table` puts in cell $(r, c)$ of arrangement $i$ the bit $3r+c$ of $i$
written in binary. This is the numbering of the weights $2^{3r+c}$ of
`_NEIGHBOURHOOD_WEIGHTS`, so entry $i$ of the table is the answer for the
neighbourhood numbered $i$. Each arrangement goes in rows $1$ to $3$ and columns
$0$ to $2$ of a cell 5<!--n:literal in the quoted code--> rows high and 4<!--n:literal in the quoted code--> columns wide (rows and columns counted
from $0$). The cells are laid side by side and 1<!--n:literal in the quoted code--> background column is added on
the left, so arrangement $i$ occupies rows $1$ to $3$ and columns $4i+1$ to
$4i+3$, with its centre at row $2$, column $4i+2$. `hits[2, 2::4]` reads these
centres.

---

## 4. Kink detection

**Code:** `afm_nanofiber_analyzer/kink_detector.py` — `KinkDetector.__call__` and
`KinkDetector.kinks_on_line`, on the centerline placed by `afm_nanofiber_analyzer/centerline.py`
(§4.2).
**Reads:** `skeleton_image`, `calibrated_image` and `bp`. **Writes:** the kink
positions and angles per fiber, the positions of the bends (defined in the next
paragraph) left unjudged next to an end (§4.4), and both gathered into one list for the whole image.

A kink is a **localized sharp bend** in a fiber, as opposed to smooth
curvature. In this chapter a place where the fiber's centerline or skeleton
changes direction is called a **bend**. A kink is a bend that the rule of §4.3
accepts; some bends are not judged even when they reach the rule (§4.4).
Detecting one requires deciding what counts as sharp and, less
obviously, deciding at what scale to look — a bend that is sharp when a fiber
is followed pixel by pixel may be a gentle curve at fiber scale.
Here the scale is the width of the fiber as it appears in the image. The probe
images a fiber wider than it is, so this width is called the **apparent width**
$W$ (how it is measured: §4.2). Two bends much closer than $W$ cannot be told
apart in the image, so $W$ is the yardstick (why: "Scale and the noise floor"
in §4.3).

`KinkDetector.__call__` places each traced component's centerline and judges the
kinks on it. Each centerline point corresponds one-to-one to a skeleton point
(§4.2), so a kink is stored as the position of the corresponding skeleton pixel:

```python
# source: afm_nanofiber_analyzer/kink_detector.py::KinkDetector.__call__
# §4.1: erase around the branch points, remove the L corners, and split into unbranched components
no_bp_skel = imp_tools.remove_bp(image.skeleton_image)
no_Lcorner_skel = imp_tools.remove_Lcorner(no_bp_skel)
# connectedComponentsWithStats numbers the pixels connected, diagonal neighbours included (the default), and returns the number of labels (the background gets one too and is counted), each pixel's label, a table with one row per label (left, top, width and height of the bounding box, and the pixel count), and the centroids
nLabels, label_image, data, center = cv2.connectedComponentsWithStats(no_Lcorner_skel)
# The branch-point map (the centerline is not measured next to a branch point, §4.2)
branch_points = getattr(image, "bp", None)
if branch_points is None:
    branch_points = imp_tools.branchedPoints(image.skeleton_image)
# Omitted: prepare the lists that collect the results
...
# Take the components one at a time
for label in range(1, nLabels):
    # Cut out the bounding box of the component
    x, y, w, h, area = data[label]
    sub_label = label_image[y:y+h, x:x+w]
    target_image = (sub_label == label).astype(np.uint8)
    try:
        # §4.1: walk from one endpoint to the other, listing the pixels in order
        _xtrack_local, _ytrack_local = imp_tools.tracking(target_image)
# Omitted: a component without exactly two endpoints is logged and skipped
...
    # Turn the coordinates in the box back into image coordinates
    _xtrack = _xtrack_local + x
    _ytrack = _ytrack_local + y
    # §4.2: place the centerline
    placed = place_centerline(
        image.calibrated_image, _xtrack, _ytrack, branch_points,
        method=self.centerline_method, aspect=pixel_aspect,
    )
# Omitted: record the apparent width and whether it was measured
...
    # §4.3 and §4.4: find the kinks, and the bends not judged, on the centerline
    judged = self.judge_line(
        placed.x, placed.y, placed.width_px, pixel_aspect)
# Omitted: record the results of the component
...
    # Add to the lists for the whole image, writing each position as the skeleton pixel of its centerline point
    all_kink_coordinate_x.extend(_xtrack[kink_indices])
    all_kink_coordinate_y.extend(_ytrack[kink_indices])
    all_kink_angles.extend(list(kink_angles))
    all_kink_excess.extend(list(judged.kink_excess))
    unjudged_point_x.extend(_xtrack[unjudged_indices])
    unjudged_point_y.extend(_ytrack[unjudged_indices])
```

### 4.1 Prepare traceable tracks

`imp_tools.remove_bp` clears a $(2r+1)$-square neighbourhood ($r$ =
`remove_size` = 1<!--c:afm_nanofiber_analyzer/imp_tools.py::remove_bp(remove_size)-->) around every branch point, cutting the skeleton at crossings
so that each remaining component is a single unbranched line. Components with
an area below `min_area` = 10<!--c:afm_nanofiber_analyzer/imp_tools.py::remove_bp(min_area)--> pixels are dropped (a fixed value, separate from
the parameter `min_area` of §3.7).

`imp_tools.remove_Lcorner` then removes the corner pixel of each L (a pixel
whose line continues only to two neighbours at a right angle, such as the one
above and the one to the left), turning the L into a diagonal step (in the
patterns below, a cell of 1<!--n:definition--> must be skeleton and a cell of 0<!--n:definition--> must be background).
The two pixels on either side of an L corner touch each other diagonally without
it, so the corner pixel is not needed to follow the line. Removing it lets the
tracking that follows step along one line one pixel at a time.

Each connected component is traced end to end by `imp_tools.tracking`, which
walks from one endpoint to the other and returns the pixel coordinates **in
order**. It starts at the endpoint that comes first when the image is read row
by row from the top left. Such an ordered list of one fiber's skeleton pixels is
called a **track** below. A component that does not have exactly two endpoints
cannot be traced; it is logged and skipped rather than aborting the image, and
it is left out of both kink detection and measurement:

```python
# source: afm_nanofiber_analyzer/imp_tools.py::remove_bp
# Erase the square around each branch point
bp = branchedPoints(imgcopy)
bp_coor = np.where(bp)
# In np.where order: bp_x is the row, bp_y the column
for bp_x, bp_y in zip(bp_coor[0], bp_coor[1]):
    imgcopy[
    max(int(bp_x) - remove_size, 0): bp_x + remove_size + 1,
    max(int(bp_y) - remove_size, 0): bp_y + remove_size + 1,
    ] = 0
# Drop the components smaller than min_area. connectedComponents numbers the components (diagonal neighbours count as connected), and np.bincount counts the pixels of each label
if min_area != 0:
    tmp_nlabels, tmp_label_image = cv2.connectedComponents(np.uint8(imgcopy))
    sizes = np.bincount(tmp_label_image.ravel())
    small_mask = sizes < min_area
    small_mask[0] = False
    imgcopy[small_mask[tmp_label_image]] = 0
```

```python
# source: afm_nanofiber_analyzer/imp_tools.py::remove_Lcorner
# The L-corner template (continuing up and left; the three omitted continue up and right, left and down, right and down)
corner = np.array([[0, 1, 0],
                   [1, 1, 0],
                   [0, 0, 0]])
...
# Mark the pixels that match any of the four templates as corners. MORPH_HITMISS of morphologyEx makes true the pixels whose three-by-three neighbourhood matches the template
for corner_pattern in [corner, corner2, corner3, corner4]:
    h = cv2.morphologyEx(src, cv2.MORPH_HITMISS, _to_cv2_hitmiss_kernel(corner_pattern))
    hits += np.where(h > 0, 1, 0).astype(np.uint8)
# Remove the corner pixels
Lremoved_img = imgcopy - hits
```

```python
# source: afm_nanofiber_analyzer/imp_tools.py::tracking
# Without exactly two endpoints the line cannot be walked
ep = endPoints(imgcopy)
ep_y, ep_x = np.where(ep)
if len(ep_y) != 2:
    raise ValueError(
        "tracking requires exactly 2 endpoints; "
        f"detected {len(ep_y)} endpoint(s)"
    )
# Omitted: start at the endpoint that comes first reading the image row by row from the top left, and end at the other
...
# Advance one pixel at a time
for i in range(np.sum(imgcopy)):
    # Erase the current pixel, then look for the pixels left in its three-by-three neighbourhood
    imgcopy[y, x] = 0
    window = imgcopy[y - 1: y + 2, x - 1: x + 2]
    direction_y, direction_x = np.where(window != 0)
    # Stop when none is left
    if len(direction_y) == 0:
        break
    # Step to the first one found and record it
    dy = int(direction_y[0]) - 1
    dx = int(direction_x[0]) - 1
    y += dy
    x += dx
    xtrack.append(x)
    ytrack.append(y)
    # Stop at the other endpoint
    if x == ep_x_end and y == ep_y_end:
        break
```

![The three steps that prepare traceable lines](images/track_preparation.png)

Figure 29<!--n:label-->: the three steps of §4.1 on a part of the bundled NDTOC scan
(`testdata/NDTOC250306.000.txt`, analyzed with the default settings) at the right edge of the
image. Grey is the height after background correction, blue the skeleton. a:
`imp_tools.remove_bp` erases the pixels (magenta boxes) in the 3<!--n:definition-->×3<!--n:definition--> square (black dashes)
centred on the branch point (black box). The short piece left to the right of the branch point
is smaller than `min_area` = 10<!--c:afm_nanofiber_analyzer/imp_tools.py::remove_bp(min_area)--> pixels and is dropped (orange boxes). b:
`imp_tools.remove_Lcorner` removes the corner pixel of an L (green box: its only neighbours are
the pixels above and to the left); the pixels on either side of it stay joined diagonally. c:
`imp_tools.tracking` walks each remaining component from the endpoint that comes first reading
the image row by row from the top left (black dot) to the other endpoint (white square); the
numbers count the pixels walked from the start, and the dashed frame is the area of a and b.
(Drawn by `scripts/make_doc_figures.py`, which looks for a place where all three steps act and
checks that each track starts at the endpoint the text names.)

Because `remove_bp` clears the branch-point neighbourhoods before tracing,
kink detection and the height sampling that shares the same tracing path never
see those pixels. This is intended: at a crossing the height belongs to no
single fiber.

### 4.2 Place the fiber's centerline from its height cross-sections

**Code:** `afm_nanofiber_analyzer/centerline.py` — `centerline.place_centerline`.

The traced skeleton decides which pixels form one fiber and in what order, but
it is a poor estimate of *where* the fiber runs. The skeleton is the medial
axis of the binarized mask, so it lies midway between the two mask boundaries.
Where a neighbour, a junction skirt or background roughness widens the mask on
one side, the axis moves with it, and the 8<!--n:definition-->-connected pixel chain adds a
staircase on top. A straight fiber whose mask happens to widen then reports a
bend.

Kinks are therefore judged on a **centerline** placed on the fiber's height,
not on the skeleton pixels. The skeleton still decides which pixels form the
fiber; the centerline decides only where each of its points lies.

#### How the centerline is placed

In this section a height cross-section taken across the fiber is read as a
hill: its top is the **crest** and the low ground on either side the
**base**. The crest is chosen by the same climb in step 1<!--n:label-->, which measures the width,
and in step 3<!--n:label-->, which places the point. How the base height is taken differs between
them, and each step says how.

With the default method (other methods can be chosen with `centerline_method`,
as described under "Choosing another centerline" below), each skeleton point is
moved onto the fiber's height in five steps:

1. `centerline.measure_apparent_width` measures the fiber's apparent width
   $W$. $W$ is one value per fiber, and every length in the steps that follow is
   a multiple of $W$, so those steps mean the same thing at any scan size.

   **Reading $W$ over one range** (`_width_in_range`). At each track point $i$,
   the height $h_i(s)$ is read along the direction perpendicular to the track
   (the normal), at distances $s$ from the point with $-R \le s \le R$, every
   0.25<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_STEP_PX--> px. This is the **cross-section** of point $i$, and $R$ is the
   **range** to either side. The first range is 12<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_SEARCH_PX--> px. The track's direction
   there is the direction between the points 3<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_TANGENT_HALF--> steps before and after it
   (`_unit_tangents`); it comes from the skeleton track alone and does not use
   $W$, so it is available before step 2<!--n:label-->, which does. Each cross-section gives
   the following values.

   - base $b_i$: the value 10<!--n:literal percentile in centerline._width_in_range--> % of the way up the values of $h_i$ sorted from
     lowest
   - crest $t_i$: the height of the first maximum reached by climbing uphill
     from $s = 0$ (`_climb_to_maximum`, the same climb as step 3<!--n:label-->)
   - half maximum $\ell_i = b_i + (t_i - b_i)/2$
   - width $w_i = s_i^{+} - s_i^{-}$, where $s_i^{-}$ and $s_i^{+}$ are the ends of
     the run in which $h_i(s) \ge \ell_i$ holds without a gap, going left and
     right from $s = 0$

   The crest is not the highest value of the cross-section, so that a fiber
   taller than the one measured, elsewhere in the range, does not set the half
   maximum. If the measured fiber has a maximum of its own, the climb stops
   there. If the measured fiber is so low that it is only a shoulder on a
   taller fiber's flank, the climb goes on to the taller fiber's crest. A taller
   fiber so close that the cross-section between them stays above the half
   maximum still widens the run across both.

   These cross-sections are not used:

   - those with $h_i(0) < \ell_i$: the track point lies on a flank, not on the
     fiber.
   - those whose run reaches either end of the range ($s = \pm R$): the
     cross-section never fell back to the half maximum, so what was measured is
     the range, not a width.

   The apparent width over range $R$, $W(R)$, is the median of $w_i$ over the
   cross-sections used. When fewer cross-sections are usable than half the
   track points, $W$ is not measured ("What placing the centerline also reports"
   below). Alongside it, $p(R)$ is the fraction of the cross-sections used whose
   run holds a single crest. A run holds a single crest when, walking from the
   highest point of the run toward either end of the run, the cross-section
   never rises by more than 0.1<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_SECOND_CREST_FRAC--> of the crest's height $t_i - b_i$ above the
   lowest point passed so far. $p(R)$ is used by the re-reading below.

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::_width_in_range
   # the normal, and the positions s at which the cross-section is read (search is the one-sided range R of the text)
   tx, ty = _unit_tangents(x, y, _WIDTH_TANGENT_HALF)
   nx, ny = -ty, tx
   offsets = np.arange(-search, search + 1e-9, _WIDTH_STEP_PX)
   # the cross-section heights h_i(s) (row: point i, column: position s). The caller has scaled y by aspect, and the height image is read at pixel rows, so Y alone is divided by aspect again
   profiles = _bilinear(
       np.asarray(height, dtype=np.float64),
       (y[:, None] + ny[:, None] * offsets[None, :]) / float(aspect),
       x[:, None] + nx[:, None] * offsets[None, :],
   )
   # crest: the first maximum climbed to from the centre (the else branch only when reading an older bundle format)
   centre = offsets.size // 2
   if peak == WIDTH_PEAK_NEAREST:
       top = profiles[np.arange(x.size),
                      _climb_to_maximum(profiles, centre, symmetric_section)]
   else:
       top = profiles.max(axis=1)
   # base and half maximum
   base = np.percentile(profiles, 10.0, axis=1)
   level = base + 0.5 * (top - base)
   above = profiles >= level[:, None]
   # the ends of the run above half maximum going left and right from the centre, and its width
   left_of_centre = above[:, :centre][:, ::-1]
   right_of_centre = above[:, centre + 1:]
   lo = centre - np.where(left_of_centre.all(axis=1), left_of_centre.shape[1],
                          np.argmin(left_of_centre, axis=1))
   hi = centre + np.where(right_of_centre.all(axis=1), right_of_centre.shape[1],
                          np.argmin(right_of_centre, axis=1))
   widths = offsets[hi] - offsets[lo]
   # runs reaching the end of the range, and points on a flank, are not used
   usable = (lo > 0) & (hi < offsets.size - 1)
   if peak == WIDTH_PEAK_NEAREST:
       usable &= above[:, centre]
   # with fewer than half the cross-sections usable, no width is measured
   if usable.sum() < max(1, x.size // 2):
       return None, 0.0
   # single crest: walk from the run's highest point to either end and measure the rise above the lowest point passed
   rows = np.flatnonzero(usable)
   run_profiles = profiles[rows]
   cols = np.arange(offsets.size)[None, :]
   in_run = (cols >= lo[rows, None]) & (cols <= hi[rows, None])
   peak_at = np.argmax(np.where(in_run, run_profiles, -np.inf), axis=1)[:, None]
   tol = _WIDTH_SECOND_CREST_FRAC * (top[rows] - base[rows])
   rightward = in_run & (cols >= peak_at)
   leftward = in_run & (cols <= peak_at)
   low_right = np.minimum.accumulate(
       np.where(rightward, run_profiles, np.inf), axis=1)
   low_left = np.minimum.accumulate(
       np.where(leftward, run_profiles, np.inf)[:, ::-1], axis=1)[:, ::-1]
   rise_right = np.max(np.where(rightward, run_profiles - low_right, -np.inf),
                       axis=1)
   rise_left = np.max(np.where(leftward, run_profiles - low_left, -np.inf),
                      axis=1)
   single = int(np.count_nonzero((rise_right <= tol) & (rise_left <= tol)))
   single_frac = single / float(usable.sum())
   # apparent width: the median width of the cross-sections used (too small a value is raised to a floor)
   width = float(np.median(widths[usable]))
   if not np.isfinite(width) or width <= 0.0:
       return None, single_frac
   return max(width, _MIN_WIDTH_PX), single_frac
   ```

   **Reading a longer range** (`measure_apparent_width`). The base $b_i$ is the
   value 10<!--n:literal percentile in centerline._width_in_range--> % of the way up the cross-section, so it lies on the background
   only while the range reaches well beyond the fiber; otherwise a fiber spread
   over many pixels, as at a fine pixel size, takes its base on its own skirt
   and reads narrow. So while the range $R$ is shorter than 1.25<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_RANGE_MIN_WIDTHS--> $W$, $R$ is
   widened to 2<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_RANGE_WIDTHS--> $W$ and the cross-sections are read again ($R$ never exceeds
   96<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_SEARCH_MAX_PX--> px). The $W$ here is the last one accepted. A longer range lowers the base,
   so the $W$ read again can be larger than before, and the widened range can
   still be too short for it; the condition is therefore checked again after
   every reading.

   A longer range, however, lowers the half maximum along with the base. The
   valley between the fiber and a neighbouring one can then stay above the half
   maximum, and the run can spread onto the neighbour; such a run holds two<!--n:count-->
   crests. A reading over a longer range is therefore accepted only when $p(R)$
   is at least one half. Otherwise the re-reading stops and the last accepted
   $W$ is used.

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::measure_apparent_width
   # scale the Y coordinates by aspect, so both axes are measured in X pixels ("Real-space geometry" below)
   y = np.asarray(ytrack, dtype=np.float64) * float(aspect)
   ...
   # the first range R
   search = _WIDTH_SEARCH_PX
   width, _single = _width_in_range(height, x, y, aspect, peak, search,
                                    symmetric_section)
   # stop once the range reaches its cap, or is long enough for the last accepted width
   while (adaptive_range and width is not None and search < _WIDTH_SEARCH_MAX_PX
          and search < _WIDTH_RANGE_MIN_WIDTHS * width):
       # widen the range to a multiple of the last accepted width (up to the cap)
       search = min(_WIDTH_SEARCH_MAX_PX,
                    max(_WIDTH_RANGE_WIDTHS * width, search + _WIDTH_STEP_PX))
       wider, single = _width_in_range(height, x, y, aspect, peak, search,
                                       symmetric_section)
       # if fewer than half the cross-sections hold a single crest, discard this reading and stop
       if wider is None or single < 0.5:
           break
       # the width is updated only when a reading is accepted
       width = wider
   ```
2. The track smoothed by a Gaussian of standard deviation $W/4$ is the
   **reference line** (Figure 30<!--n:label-->, dashed in a); $\mathbf{f}_i$ is its position at point $i$. Counted in
   points, the standard deviation is $(W/4)/\Delta$, where $\Delta$ is the mean
   distance between neighbouring track points. Before smoothing, both ends of
   the track are extended straight in their own direction
   (`_smooth_extrapolated`); extending them by repeating the end value would
   pull the ends inward along the track. Each reference point is the origin
   from which that point's lateral position is measured, and the unit vector
   $\mathbf{n}_i$ perpendicular to the reference line gives the direction it is
   measured in: the normal to the fiber. The smoothed position is not used as
   the centerline itself, because that would round real corners; the
   centerline's position is set by the lateral offset $y_i$ measured from the
   height in the next step.

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::_refine
   # scale the Y coordinates by aspect (a stands for aspect from here on)
   a = float(aspect)
   y = y * a
   width = float(width_px)
   # mean distance between neighbouring points
   mean_step = max(float(np.hypot(np.diff(x), np.diff(y)).mean()), 1e-9)
   # the smoothing widths (multiples of W) differ for the wide method
   wide = method == HALF_MAX_05W_CENTERLINE
   frame_widths = _WIDE_SMOOTH_WIDTHS if wide else _FRAME_SIGMA_WIDTHS
   offset_widths = _WIDE_SMOOTH_WIDTHS if wide else _OFFSET_SMOOTH_WIDTHS
   # reference line: the track, ends extended, smoothed by a Gaussian
   sigma = frame_widths * width / mean_step
   fx = _smooth_extrapolated(x, sigma)
   fy = _smooth_extrapolated(y, sigma)
   # normal: the unit vector perpendicular to the reference line
   tx = np.gradient(fx)
   ty = np.gradient(fy)
   norm = np.hypot(tx, ty)
   norm[norm == 0.0] = 1.0
   nx, ny = -ty / norm, tx / norm
   ```

3. `centerline.refine_centerline` (computed by `_refine`) reads, at each point
   $i$, the height $h_i(s)$ at distance $s$ from the reference point along the
   normal, for $-2.25\,W \le s \le 2.25\,W$ ($2.25\,W$ is the sum of the $0.75\,W$
   within which step 4<!--n:label--> counts the crest as near (`_CREST_REACH_WIDTHS`) and the $1.5\,W$
   within which the base and half maximum are found below
   (`_HALF_MAX_REACH_WIDTHS`)), every 0.25<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_STEP_PX--> px. The positions $s$
   are laid out from $s = 0$ outward at the same spacing on both sides, so the
   two sides are read at mirrored positions: tracing a fiber the other way
   reverses the normal and mirrors every cross-section, so reading the two
   sides at different positions would move the centerline, and every curvature
   and kink read from it, with the direction the fiber happened to be traced
   in. Each cross-section gives the following values.

   - crest position $k_i$: the first maximum reached by climbing uphill from
     $s = 0$ (`_climb_to_maximum`, the same climb as step 1<!--n:label-->). Where the
     cross-section rises on both sides of $s = 0$, it is climbed to the nearer
     maximum, and to the higher one when both are equally near. It is not the
     highest point read, so a higher neighbour cannot capture the centerline.
     The crest height is $t_i = h_i(k_i)$.
   - base $b_i$: the lower of the minima within $1.5\,W$ on each side of the
     crest
   - half maximum $\ell_i = b_i + (t_i - b_i)/2$
   - offset $y_i = (x_i^{-} + x_i^{+})/2$, where $x_i^{-}$ and $x_i^{+}$ are
     the positions, within $1.5\,W$ of the crest on the left and right, where
     the cross-section first falls below the half maximum seen from the crest.
     Each is interpolated linearly between the two<!--n:count--> neighbouring samples on
     either side of the half maximum.

   That is, the point is placed at the **midpoint of the two positions where
   the cross-section falls to the half maximum** (Figure 30<!--n:label--> b).

   ![Placing the centerline on the cross-sections](images/centerline_placement.png)

   Figure 30<!--n:label-->: steps 2–5<!--n:label--> on a synthetic height image of a fiber with a taller fiber
   beside it. The last line of each panel title is the code that makes its quantity
   (in `_refine` for b to d); the constants that set the grey band and the range
   of the dotted lines are written in the legend and beside the dotted line.
   The skeleton track is not computed by the analysis but made for
   the figure: the fiber's crest pulled toward the taller fiber where the two
   come close, as a skeleton is where the mask widens on that side. a: the skeleton track (blue pixels), the reference line of step 2<!--n:label--> (dashed) and
   the centerline placed in step 5<!--n:label--> (purple; what `centerline.place_centerline` returns); the yellow lines are
   the cross-sections drawn in b and c. b: step 3<!--n:label-->, a cross-section along the normal of the
   reference line. From the reference-line point it is climbed to the first crest
   (orange), not to the taller fiber's crest further along it; the base is the
   lower minimum within $1.5\,W$ of the crest (grey band), and the point is placed
   at the midpoint of the two half-maximum crossings (purple diamond). c: an example of a cross-section step 4<!--n:label--> does not use; where the
   two fibers come closer, the cross-section does not fall to the half maximum
   within $1.5\,W$ of the crest on the taller fiber's side, so it is not used
   (step 4<!--n:label-->). d: the smoothing of step 4<!--n:label-->: the offset measured on each cross-section used (dots) and the
   offsets after Whittaker smoothing (purple), which the centerline is placed
   with; in the grey range the cross-sections are not used and the offset is
   interpolated. The dotted lines above and below are $\pm 0.75\,W$, to which the
   offset is clipped. (Drawn by `scripts/make_doc_figures.py`, which repeats the
   cross-sections and checks that they give the centerline
   `centerline.place_centerline` returns.)

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::_climb_to_maximum
   # from the differences between neighbouring samples: which way the section rises, and where the climb stops
   n, ns = prof.shape
   dif = np.diff(prof, axis=1)
   k = np.full(n, c)
   rises_right = dif[:, c] > 0
   rises_left = dif[:, c - 1] < 0
   stop_right = dif[:, c:] <= 0
   right_end = np.minimum(
       np.where(stop_right.any(1), stop_right.argmax(1), stop_right.shape[1]) + c, ns - 1)
   stop_left = dif[:, :c][:, ::-1] >= 0
   left_end = c - np.where(stop_left.any(1), stop_left.argmax(1), c)
   # only when reading an older bundle format: rising on both sides, climb right
   if not symmetric:
       k = np.where(rises_right, right_end, k)
       return np.where(~rises_right & rises_left, left_end, k)
   # rising on both sides: climb to the nearer maximum, or the higher one if equally near
   rows = np.arange(n)
   right_steps = right_end - c
   left_steps = c - left_end
   right_wins = (right_steps < left_steps) | (
       (right_steps == left_steps) & (prof[rows, right_end] > prof[rows, left_end]))
   left_wins = (left_steps < right_steps) | (
       (right_steps == left_steps) & (prof[rows, left_end] > prof[rows, right_end]))
   k = np.where(rises_right & (~rises_left | right_wins), right_end, k)
   return np.where(rises_left & (~rises_right | left_wins), left_end, k)
   ```

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::_refine
   # reach: the range within which the crest counts as near the reference point (used by the test of step 4 and the clipping of step 5). half_reach: the range on either side of the crest searched for the base and half maximum. The section is read over their sum
   reach = _CREST_REACH_WIDTHS * width
   half_reach = _HALF_MAX_REACH_WIDTHS * width
   # positions s laid out from the reference point at the same spacing on both sides (the else branch only when reading an older bundle format)
   if symmetric_section:
       half_grid = np.arange(0.0, reach + half_reach + 1e-9, _WIDTH_STEP_PX)
       s = np.concatenate((-half_grid[:0:-1], half_grid))
   else:
       s = np.arange(-(reach + half_reach), reach + half_reach + 1e-9, _WIDTH_STEP_PX)
   ns = s.size
   # the cross-section heights h_i(s). The height image is read at pixel rows, so Y is divided by a again
   prof = _bilinear(img, (fy[:, None] + ny[:, None] * s[None, :]) / a,
                    fx[:, None] + nx[:, None] * s[None, :])
   rows = np.arange(n)
   col = np.arange(ns)[None, :]
   # crest
   c = int(np.argmin(np.abs(s)))
   k = _climb_to_maximum(prof, c, symmetric_section)
   peak = prof[rows, k]
   # a test of step 4: is the crest near the reference point
   within_reach = np.abs(s[k]) < reach - 0.5 * _WIDTH_STEP_PX
   # base and half maximum, within a fixed reach on either side of the crest
   window = np.abs(s[None, :] - s[k][:, None]) <= half_reach
   left = window & (col < k[:, None])
   right = window & (col > k[:, None])
   left_min = np.where(left, prof, np.inf).min(1)
   right_min = np.where(right, prof, np.inf).min(1)
   left_min = np.where(np.isfinite(left_min), left_min, peak)
   right_min = np.where(np.isfinite(right_min), right_min, peak)
   base = np.minimum(left_min, right_min)
   amplitude = peak - base
   level = base + 0.5 * amplitude
   # the first sample below half maximum on each side, seen from the crest
   below = prof < level[:, None]
   li = np.where(left & below, col, -1).max(1)
   ri = np.where(right & below, col, ns).min(1)
   # a test of step 4: crest near, half maximum reached on both sides, and a hill at all
   resolved = within_reach & (li >= 0) & (ri < ns) & (amplitude > 0)
   # offset: the half-maximum crossings interpolated between samples, and their midpoint
   offset = s[k].astype(np.float64)
   r = np.nonzero(resolved)[0]
   if r.size:
       jl = li[r]
       pl0 = prof[r, jl]
       pl1 = prof[r, jl + 1]
       xl = s[jl] + (level[r] - pl0) / np.where(pl1 != pl0, pl1 - pl0, 1.0) * _WIDTH_STEP_PX
       jr = ri[r]
       pr0 = prof[r, jr - 1]
       pr1 = prof[r, jr]
       xr = s[jr - 1] + (pr0 - level[r]) / np.where(pr0 != pr1, pr0 - pr1, 1.0) * _WIDTH_STEP_PX
       offset[r] = 0.5 * (xl + xr)
   ```

4. A cross-section that cannot locate this one fiber is marked unreliable, and
   its offset is interpolated from the reliable points around it instead of
   measured. These are as follows (Figure 30<!--n:label--> c shows a cross-section of the
   fourth kind):
   - sections within $W$ of a branch point;
   - sections whose half-maximum width $x_i^{+} - x_i^{-}$ exceeds $1.5\,W$
     (two fibers side by side);
   - sections whose reference point lies outside the half-maximum run of the
     hill found ($x_i^{-} \le 0 \le x_i^{+}$ does not hold; the hill belongs to
     another fiber, not this one);
   - sections where, within $1.5\,W$ of the crest, the half-maximum crossing is
     missing on at least one side;
   - sections whose crest, found by climbing, does not lie within $0.75\,W$ of
     the reference point (`_CREST_REACH_WIDTHS`; a distant crest belongs to
     another object; the limit is taken inside $0.75\,W$ by half the step at
     which the section is read, a step of 0.25<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_STEP_PX--> px);
   - sections whose hill height $t_i - b_i$ is 0<!--n:analytic (no hill)-->, and sections whose hill height (crest minus base) is below
     0.25<!--c:afm_nanofiber_analyzer/centerline.py::_MIN_CREST_AMPLITUDE_FRAC--> of the median (too faint). The median is taken over the sections of
     none of the second to fifth kinds whose hill height is not 0<!--n:analytic (no hill)--> (sections
     near a branch point included).

   The offsets are joined along the track by Whittaker smoothing (Whittaker,
   1922<!--n:citation-->, *Proc. Edinburgh Math. Soc.* 41<!--n:citation-->, 63–75<!--n:citation-->; Eilers, 2003<!--n:citation-->, *Anal. Chem.*
   75<!--n:citation-->(14<!--n:citation-->), 3631–3636<!--n:citation-->): the smoothed
   offsets $z_i$ are kept close to the measured offsets $y_i$ and change little
   from one point to the next, by minimizing

   $$
   \min_{z} \; \sum_i w_i\,(z_i - y_i)^2 + \lambda \sum_i (z_{i+1} - z_i)^2
   $$

   The weight $w_i$ is 1<!--n:definition--> at a reliable point and 0<!--n:definition--> at an unreliable one, and all
   points are solved together (`_whittaker_first_order`). An unreliable point's
   offset therefore becomes the value that joins the reliable points on either
   side smoothly (this is the interpolation; Figure 30<!--n:label--> d), and the reliable points' offsets
   are smoothed slightly as well. A larger $\lambda$ smooths more;
   $\lambda = (W/4 \div \text{point spacing})^2$ (the point spacing is the mean
   distance between neighbouring track points, so this is $W/4$ counted in
   points, squared).

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::_refine
   # keep only sections whose reference point lies inside the half-maximum run, and whose run is not too wide
   owns = (xl <= 0.0) & (xr >= 0.0)
   narrow = (xr - xl) <= _MAX_SECTION_WIDTHS * width
   resolved[r[~(owns & narrow)]] = False
   # drop sections whose hill is too low against the median of the located sections
   typical = float(np.median(amplitude[resolved])) if resolved.any() else float(np.median(amplitude))
   weight = (resolved & (amplitude >= _MIN_CREST_AMPLITUDE_FRAC * typical)).astype(np.float64)
   ...
   # drop sections near a branch point
   if branch_points is not None:
       mask = np.asarray(branch_points)
       radius = _JUNCTION_WIDTHS * width
       x0 = max(int(np.floor(x.min() - radius)), 0)
       x1 = min(int(np.ceil(x.max() + radius)) + 1, mask.shape[1])
       y0 = max(int(np.floor((y.min() - radius) / a)), 0)
       y1 = min(int(np.ceil((y.max() + radius) / a)) + 1, mask.shape[0])
       by, bx = np.nonzero(mask[y0:y1, x0:x1])
       if bx.size:
           d2 = ((x[:, None] - (bx + x0)[None, :]) ** 2
                 + (y[:, None] - (by + y0)[None, :] * a) ** 2).min(1)
           weight[d2 < radius * radius] = 0.0
   # join the offsets smoothly, and clip them for step 5
   lam = (offset_widths * width / mean_step) ** 2
   lateral = np.clip(_whittaker_first_order(offset, weight, lam), -reach, reach)
   reliable = weight > 0.0
   ```

   The `...` in the excerpt above leaves out code that runs only when another
   centerline method is chosen ("Choosing another centerline" below).

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::_whittaker_first_order
   n = target.size
   if n == 1:
       return target.astype(np.float64).copy()
   # the z minimizing the expression above solves a tridiagonal linear system
   main = weight + 1e-6 + lam * np.concatenate([[1.0], np.full(n - 2, 2.0), [1.0]])
   off = np.full(n - 1, -lam)
   return _solve_tridiagonal(off, main, off, weight * target)
   ```

   Setting the derivative of the expression above with respect to $z_i$ to
   0<!--n:definition--> gives, for each point $i$,

   $$
   (w_i + \lambda d_i)\,z_i - \lambda z_{i-1} - \lambda z_{i+1} = w_i\,y_i ,
   $$

   where $d_i$ is the number of neighbours of point $i$: 1<!--n:definition--> at either end and
   2<!--n:definition--> elsewhere (at an end, the term for the missing neighbour is absent too).
   `main` in the code is the coefficient of $z_i$ on the left (`weight` is
   $w_i$, the `lam` term is $\lambda d_i$), `off` is the coefficient $-\lambda$
   of the neighbours, and the right-hand side `weight * target` is $w_i y_i$
   (`target` is the measured offset $y_i$). `main` also has `1e-6` added (next
   paragraph). `_solve_tridiagonal` takes the diagonal just below, the
   diagonal, the diagonal just above, and the right-hand side, in that order.

   Because of the small constant `1e-6` added to `main`, the solution is unique
   even when every weight is zero (no point is reliable). Without it, the
   expression above would then reduce to $\lambda \sum_i (z_{i+1} - z_i)^2$,
   which does not change when the same number is added to every $z_i$, so the
   solution would not be unique. With it, the solution in that case has every
   $z_i$ equal to zero (the right-hand side `weight * target` is zero), and the
   centerline stays on the reference line.

5. Each centerline point is placed at its reference point moved along the
   normal by its offset, $\mathbf{f}_i + z_i\,\mathbf{n}_i$ (purple in Figure 30<!--n:label--> a). The offset is
   clipped to $\pm 0.75\,W$ (the `np.clip` in the excerpt above), and the point
   is kept between the outermost pixel centres of the image. At a fiber that
   runs off the scan, steps 2–4<!--n:label--> can otherwise carry the last points past the
   edge, where no height was measured.

   ```python
   # source: afm_nanofiber_analyzer/centerline.py::_refine
   # move the reference point along the normal by the smoothed offset
   line_x = fx + nx * lateral
   line_y = fy + ny * lateral
   ...
   # keep the point between the outermost pixel centres of the image
   line_x = np.clip(line_x, 0.0, img.shape[1] - 1.0)
   line_y = np.clip(line_y / a, 0.0, img.shape[0] - 1.0)
   ```

Steps 1–5<!--n:label--> above are called together by the following function. Kink detection
and GUI04 both place the centerline with it:

```python
# source: afm_nanofiber_analyzer/centerline.py::place_centerline
# Step 1: measure the apparent width W
width, measured = measure_apparent_width(
    height, x, y, return_measured=True, aspect=aspect, peak=width_peak,
    adaptive_range=width_adaptive, symmetric_section=symmetric_section)
# Step 2 on: with W as the scale, place each point by the chosen method, mark the reliable points and read the crest heights
lx, ly, reliable, crest = _refine(
    height, x, y, width, branch_points, method, aspect, symmetric_section)
return CenterlineResult(lx, ly, float(width), bool(measured), reliable, crest)
```

`width_peak`, `width_adaptive` and `symmetric_section` are arguments that choose
which bundle format's way of reading the apparent width $W$ and the
cross-sections is used. The preprocessing, `KinkDetector.__call__`, does not
pass them and uses the defaults (the current format's way). Code that opens a
bundle passes the way its kinks were judged with (see the paragraph on bundle
formats below).

**Physical geometry.** The steps above, and the kink rule of §4.3, compute
directions, normals and distances. On a scan whose X and Y pixel sizes differ,
doing that in pixel coordinates would give the angles of the pixel grid rather
than of the specimen. So `aspect`, the Y pixel size over the X pixel size
(`bundle_schema.pixel_aspect`, from the recorded scan size and the stored
array shape), scales every Y coordinate before the geometry is computed, and
the height image is read back at pixel rows. Lengths are then in X pixels,
including $W$, and the centerline is returned in pixel coordinates. A scan
with no recorded scan size is treated as having square pixels. In the code,
`measure_apparent_width` and `_refine` multiply the Y coordinates by `aspect`
at the start (`_refine` calls it `a`), and divide by `aspect` to go back to
pixel rows only when reading an array laid out in pixel rows (the height image
and the branch-point map) and when returning the centerline:

```python
# source: afm_nanofiber_analyzer/bundle_schema.py::pixel_aspect
# Without a recorded scan size the pixels are taken as square
if not scan_size_um:
    return 1.0
# The Y sampling interval divided by the X sampling interval
rows, cols = int(stored_shape[0]), int(stored_shape[1])
return (pixel_size_nm(scan_size_um[1], rows)
        / pixel_size_nm(scan_size_um[0], cols))
```

The result has exactly one point per skeleton point. That is what lets a kink
judged on the centerline be stored at a skeleton pixel in the bundle, and what
lets exclusions and connections (in GUI04, removing a fiber from the
measurement by hand, or joining fragments cut apart at a crossing) be recorded
by skeleton pixel coordinates while everything drawn and measured uses the
centerline.

The preprocessing pipeline (GUI01 and `cli.py process`) builds the centerline
with this function when it judges kinks, and
`fiber_tracking_image.FiberTrackingImage` builds it again with the same
function when a bundle is opened, so the kinks shown and the centerline they
sit on come from one computation.

A bundle records a format version, and the line kinks were judged on differs by
format. Which line a bundle's fibers are rebuilt on when it is opened is decided
by that format (`bundle_schema.centerline_from_meta`). Which release writes which
format is recorded in `CHANGELOG.md`. The "skeleton track" in the table is the
ordered skeleton pixels traced in §4.1. A bundle of format 1.2<!--n:bundle format version--> or later
records which kind of centerline the analysis used
(`bundle_schema.CENTERLINE_KEY`). From format 1.3<!--n:bundle format version--> the centerline and
the kinks are computed in physical geometry, and a reader rebuilds the
centerline with the aspect of the recorded scan size
(`bundle_schema.pixel_aspect_from_meta`); an older bundle is rebuilt in the
pixel geometry it was judged in. From format 1.4<!--n:bundle format version--> the apparent width $W$ of
step 1<!--n:label--> is read from each section's first crest uphill; a reader rebuilds a bundle
of format 1.1<!--n:bundle format version--> to 1.3<!--n:bundle format version--> with $W$ read halfway to each section's highest value, as
it was judged (`bundle_schema.width_peak_from_meta`). From format 1.5<!--n:bundle format version--> the
$W$ of step 1<!--n:label--> is read over a range widened to suit the fiber; a reader rebuilds an
older bundle with $W$ read over the fixed range of
±12<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_SEARCH_PX--> px, as it was judged (`bundle_schema.width_range_adaptive_from_meta`).
From format 1.7<!--n:bundle format version--> the
cross-sections of steps 1<!--n:label--> and 3<!--n:label--> are read and climbed without preferring one side
of the fiber; a reader rebuilds an older bundle with the climb that goes toward
one fixed side of the normal when both sides rise, and with the
cross-section of step 3<!--n:label--> read from one end of its range, as it was judged
(`bundle_schema.symmetric_section_from_meta`). What formats 1.6<!--n:bundle format version--> and
1.8<!--n:bundle format version--> changed is whether bends below the kink threshold are stored; the
centerline is placed the same way. The current format is 1.8<!--n:bundle format version-->
(`bundle_schema.BUNDLE_FORMAT_VERSION`).

| Bundle format | Kinks were judged on | Rebuilt on |
|---|---|---|
| 1.7<!--n:bundle format version--> to 1.8<!--n:bundle format version--> | the recorded kind of centerline, in physical geometry, with $W$ from the first crest uphill, read over a widened range; sections read without preferring either side | the same centerline, the same $W$ |
| 1.5<!--n:bundle format version--> to 1.6<!--n:bundle format version--> | the recorded kind of centerline, in physical geometry, with $W$ from the first crest uphill, read over a widened range | the same centerline, the same $W$ |
| 1.4<!--n:bundle format version--> | the recorded kind of centerline, in physical geometry, with $W$ from the first crest uphill | the same centerline, the same $W$ |
| 1.3<!--n:bundle format version--> | the recorded kind of centerline, in physical geometry, with $W$ from the highest value of each section | the same centerline, the same $W$ |
| 1.2<!--n:bundle format version--> | the recorded kind of centerline, in pixel geometry | the same centerline, in pixel geometry |
| 1.1<!--n:bundle format version--> | the default centerline (half-maximum midpoint) | the default centerline |
| 1.0<!--n:bundle format version--> | the skeleton track | the skeleton track, until the bundle is re-analyzed |

#### What placing the centerline also reports

`centerline.place_centerline` returns the centerline together with three things
the numbers built on it depend on, as a `centerline.CenterlineResult`:

- **$W$ and whether it was measured.** Every length of the kink rule is a
  multiple of $W$, so $W$ itself is the yardstick a fiber's kinks were judged
  with. $W$ includes the probe's broadening as well as the fiber's own width.
  When fewer than half of the track points have a cross-section whose
  half-maximum run could be measured, or the measured $W$ is zero or not
  finite, `centerline.FALLBACK_WIDTH_PX` (8<!--c:afm_nanofiber_analyzer/centerline.py::FALLBACK_WIDTH_PX--> px) is substituted. The fallback
  is a pixel count, not a multiple of the fiber's width, so the substitution is
  reported rather than hidden: each fiber carries its $W$ (`Fiber.width_px`,
  `Fiber.width_measured`) into GUI04's fiber table and the CSV, and the bundle
  records the image's median $W$ and how many components used the fallback
  (`bundle_schema.APPARENT_WIDTH_KEY`).

  A fiber measured narrower than 2<!--c:afm_nanofiber_analyzer/centerline.py::_MIN_WIDTH_PX--> px (`centerline._MIN_WIDTH_PX`) is given
  2<!--c:afm_nanofiber_analyzer/centerline.py::_MIN_WIDTH_PX--> px instead, for two reasons. The fallback would judge its kinks at several
  times its own width. Its measured $W$ would shrink the rule's window (§4.3) to
  one step of the pixel staircase, where the staircase and pixel noise read as
  bends.
- **Which points were located.** A point interpolated in step 4<!--n:label--> lies on the
  reference line, moved by an offset interpolated from the reliable points on
  either side (beyond the last reliable point at a track end, that point's
  offset is kept). Only the offset is interpolated; the reference line is the
  skeleton track smoothed over $W/4$, which keeps the track's bends, so a kink
  or a curvature found on an interpolated run has the shape of the skeleton,
  not of the height. Each point carries a flag saying whether it was reliable
  (`Fiber.line_reliable`), and the fraction of reliable points appears in the
  table and the CSV.
- **The crest height.** The fiber's height at each point is the **height of
  the crest of its cross-section** (`CenterlineResult.crest`), not the image interpolated at
  the centerline. The centerline sits at the half-maximum midpoint, which on an
  asymmetric section lies beside the crest rather than on it, where the height
  is lower than the crest. The crest height is read on the section sampled at
  fine steps (by bilinear interpolation, filling a value between pixel centres by
  straight lines along the rows and columns of the 4<!--n:count--> surrounding pixels), at
  the crest of step 3<!--n:label-->: the first local maximum reached by climbing uphill from
  the reference-line point. It is not necessarily the maximum over the whole section read. Where the
  section could not be resolved, the maximum within $W/4$ of the interpolated
  point is used instead. At either kind of point, the height read at the
  centerline is used when it is the higher of the two, so the crest height is
  never below the height at the centerline. How much lower a fiber reads at the
  centerline is in [Evaluation on particular data](validation.md) §4.10. `Fiber.height`, the height profile, and every height
  statistic read this crest height.

#### Choosing another centerline

The half-maximum midpoint smoothed with a standard deviation of $W/4$ is the
default, but `centerline_method` (GUI01's Kinkdetector group,
`cli.py process --centerline`) selects one of the 8<!--c:afm_nanofiber_analyzer/centerline.py::len(CENTERLINE_METHODS)--> centerlines in
`centerline.CENTERLINE_METHODS`. The default is an empirical choice, made from
comparisons on synthetic data and the bundled scans
([Evaluation on particular data](validation.md) §4.2, §4.3); the others remain
selectable so the choice can be checked on the user's own images.

Every one of them keeps the skeleton's decision of which pixels form a fiber and
returns one point per skeleton point. They share the way a cross-section is read
(the climb to the crest and the reliability tests at the half-maximum level;
`"quarter_max"` and `"centroid"` add one more test, see below) and differ mainly
in where each point is placed.

The code of each is quoted in [GUI04 fiber measurements](gui04_measurements.md)
§2.8. The table gives where each centerline places its points ("smoothed over"
is the standard deviation of a Gaussian for the reference line and the
skeleton, and the width that sets $\lambda$ of step 4<!--n:label--> for the offsets).

| `centerline_method` | Where each point is placed |
|---|---|
| `"half_max_025w"` (default) | half-maximum midpoint; reference line and offsets smoothed over $W/4$ |
| `"half_max_05w"` | the same, smoothed over $W/2$ |
| `"skeleton_pixels"` | the skeleton pixel itself |
| `"smoothed_skeleton_05w"`, `"smoothed_skeleton_1w"` | the skeleton smoothed along its length, over $W/2$ for `_05w` and over $W$ for `_1w` |
| `"quarter_max"` | midpoint of the quarter-maximum crossings |
| `"centroid"` | height-weighted centroid above the base |
| `"crest"` | the section's crest, placed between the points the section was read at by a parabola |

Besides where the point is placed, they differ as follows:

- `"half_max_05w"` smooths the reference line and the offsets over $W/2$.
- `"quarter_max"` and `"centroid"` interpolate, as unreliable, a section where
  the level they read is not reached within $1.5\,W$ of the crest on at least one
  side, so
  the points marked reliable, and with them the crest heights (an unreliable
  point takes the nearby maximum), can differ from the default's.

A fibril with an anisotropic cross-section (one whose shape differs with
direction) turns the highest part of its cross-section to alternating sides as
it twists. Twisted cellulose nanofibrils have been imaged by AFM. The images
Usov et al. show (Fig. 2<!--n:citation--> of their paper), however, are amplitude images, not the
height images this document deals with, and in amplitude images the twist is
observable only where the cross-section has distinct corners (Usov et al., 2015<!--n:citation-->,
*Nat. Commun.* 6<!--n:citation-->, 7564<!--n:citation-->). A centerline placed at the crest (`"crest"`) therefore swings from
side to side of the fiber's axis; that is why the default uses the half-maximum
midpoint rather than the crest ([Evaluation on particular data](validation.md)
§4.2). With a blunt probe that swing is in the image itself, and no centerline
read from the height can remove it.

The kink rule is the same on every centerline, and so are its lengths in
multiples of W, so a centerline that carries more lateral noise than the
default reports more bends for that reason alone. Lengths, heights and kinks
all change with the centerline, so results obtained on different centerlines
cannot be compared with each other.

### 4.3 Judge each bend by its excess turning

**Code:** `KinkDetector.judge_line` (`KinkDetector.kinks_on_line` returns part of
the same judgement as a tuple of 3<!--n:count-->: the kink indices, the kink angles and the
indices of the bends left unjudged).

In this section a place where the centerline changes direction is a **bend**. A
bend is a candidate; only a bend the rule below accepts is a **kink**.

#### The excess-turning rule

A kink is a place where the fiber changes direction sharply within a short
distance; a place where it only curves gently is not a kink. The rule reads how
the direction of the fiber changes along its centerline (§4.2) and measures
the part of that change that the fiber's gentle curving does not explain. Every
length below is in units of the apparent width $W$ measured on that fiber in
§4.2.

**Reading the direction along the centerline**

At each position on the centerline, the direction in which the fiber runs,
expressed as an angle, is the **heading** $\theta(s)$ there; $s$ is the length
measured along the centerline from its end (arc length). Where the fiber runs
straight the heading does not change, where it curves gently it changes little
by little, and at a kink it changes by a large amount within a short distance.
The difference between the headings at two positions is the **turning**
between them.

The heading is computed as follows (`kink_detector._heading_profile`). The
centerline is resampled every 0.5<!--c:afm_nanofiber_analyzer/kink_detector.py::_HEADING_STEP_PX--> px of arc length, the direction from each point
to the next is taken, and the sequence is smoothed with a Gaussian of standard
deviation $W/4$, because wiggles of the centerline shorter than $W/4$ are not
the fiber's shape.

**Measuring the angle at a point misses a rounded corner**

The most direct way to measure a corner is the angle, at each point of the
centerline, between the two segments that join it to its neighbours before and
after it. If the corner turned at a single point, this angle would be the corner
itself. In an image it does not: the AFM probe (the tip that traces the sample
surface) rounds a corner over about half a width on either side (this is why
the arms of the stored angle start half a width away from the bend, see *The
angle stored for a kink* below), so the
corner's turning is spread over about $W$ of the centerline. The centerline has
one point per skeleton pixel, so a neighbouring point is only about one pixel
away, and the angle between the segments to the neighbours shows only part of
the spread turning.

At a corner of a real fiber of a bundled scan, the centerline is smooth, and
on straight parts the angle between the segments to the neighbours is small. At
the corner this angle stays below the threshold as well, because the turning is
shared among several points before and after it (Figure 31<!--n:label-->, blue in b).

![The angle at each point and the turning across the window at a corner of a real fiber](images/kink_point_angles.png)

Figure 31<!--n:label-->: a corner of one fiber of the bundled tunicate scan
(`testdata/TunicateACTOCCNF.txt`), analyzed with the default
settings; the same fiber as in Figure 35<!--n:label-->. a: the background-corrected height
around the corner (grey) with the centerline's points (yellow). Green is the
window placed on the corner ($p \pm c$). Blue joins the point that, within $W$ of
the corner, has the largest angle between the segments to its neighbours, to
those two neighbours. b: along the centerline, the angle between the segments
to the neighbouring points at each point (blue) and the turning across the
window $|T(p)|$ (purple). The dotted line is the threshold, the green band the
window of a, and the grey bands at both ends the stretches within $1.5\,W$ of an
end, where bends are not judged (§4.4). The last line of each title is the code
that makes its quantity: $|T(p)|$ is the turning `KinkDetector.judge_line`
computes, and the angle between the segments to the neighbouring points is not
used in the judgement (it is computed for this figure only).

**Measuring across a longer piece picks up gentle curving too**

To take in the whole rounded corner, the headings are compared at the two ends
of a longer piece. The rule takes the piece of length $2c$ ($c = 0.75\,W$)
centred on a position $p$ as the **window** and its turning
$T(p) = \theta(p + c) - \theta(p - c)$ as the turning across the window. The
probe spreads a corner's turning over about $W$ of the centerline, so a length
of $1.5\,W$ holds the whole rounded corner even when its centre is placed a
little off. As Figure 31<!--n:label--> b shows, the turning read this way passes the threshold
at the corner and stays near 0<!--n:analytic (a straight line does not turn)--> on straight parts.

But this turning appears wherever the fiber curves, corner or not. On a piece
that curves with radius $R$, the headings at the two ends of the window differ
by $2c/R$ radians. A gentle curve of radius $3\,W$ already gives 29<!--x:degrees(2 * 0.75 / 3)-->°, and a
slightly tighter curve would pass the default threshold of 30<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg|180 - v-->° at every
position along it, although it has no corner at all. A corner on a curve also
reads larger than it is, because the curve's share is added to it.

**Estimating the curving just outside and subtracting it**

A corner and gentle curving differ in a way that can be seen: a corner's turning
happens only inside the window, while gentle curving goes on in the same way
outside it. The rule therefore takes a piece of length $f = W$ just outside the
window before and after it, the **flanks**, and measures how much the fiber
turns per length there, the **turning rate**. If the fiber kept turning at that
rate inside the window, the window's turning would be the rate times $2c$. What
is left when this is subtracted from the actual turning is the **excess
turning** $E$: the turning that happens only inside the window and that the
fiber's gentle curving does not explain. As formulas:

$$
T(p) = \theta(p + c) - \theta(p - c), \qquad c = 0.75\,W
$$

$$
r_{\text{L}} = \frac{\theta(p - c) - \theta(p - c - f)}{f}, \qquad
r_{\text{R}} = \frac{\theta(p + c + f) - \theta(p + c)}{f}, \qquad f = W
$$

$$
E(p) = |T(p)| - 2c \, \max\bigl(0,\ \min(\operatorname{sgn} T(p)\, r_{\text{L}},\ \operatorname{sgn} T(p)\, r_{\text{R}})\bigr)
$$

$r_{\text{L}}$ and $r_{\text{R}}$ are the turning rates on the flank before and the flank after.
Two rules decide which rate is subtracted:

- **The smaller rate is used**: only the smaller of the two rates is
  subtracted, because a corner where a curve ends has one curved side and one
  straight side and is still a corner. The straight side's rate is 0<!--n:analytic (a straight line does not turn)-->, so
  such a corner keeps all of its turning.
- **Nothing is subtracted when a side turns the other way**: the rates are
  multiplied by the sign of $T$, $\operatorname{sgn} T(p)$, so only a side
  turning the same way as the window counts; when either side turns the other
  way, nothing is subtracted (see *Flanks that do not turn evenly* below).

**Flanks that turn at the same rate**

When both flanks turn at the same rate, that rate is subtracted. A corner
between straight parts has flanks that do not turn, so nothing is subtracted and
$E = T$; a corner partway along a curve loses only the curve's share; and a part
that curves at a steady rate loses all of its turning, so $E$ is close to 0<!--n:analytic (an arc turns at one rate)-->
(Figure 32<!--n:label-->).

In Figures 32<!--n:label--> to 33<!--n:label--> the upper panels show the fiber (a grey band $W$ wide) and its
centerline, with the window coloured green and the flanks hatched. The front
end of the window is marked by a short pink bar and the back end by an orange
one; the pink dashed line is the tangent to the centerline at the front end,
the orange dashed line the tangent at the back end (drawn to both sides), and
the angle between them is $T$. The black dash-dot curve is the centerline
assumed to keep turning from the front end at the smaller flank rate; the angle
between its tangent at its end (the black dotted line) and the orange dashed
line is $E$. The blue × marks are the kinks the detector finds. The lower
panels plot the heading along the same lines, each colour and the hatching
meaning the same as above. A straight line keeps one heading, so each tangent of
the upper panel appears below as a horizontal line drawn the same way, at the
heading of its point, and $T$ and $E$ are the gaps between these lines, drawn as
arrows at the front and back ends of the window.

![The shape and heading of three lines, with the turning T and the excess E](images/kink_heading.png)

Figure 32<!--n:label-->: 3<!--n:count--> synthetic centerlines (given directly to the detector, not taken from an
image; apparent width $W$ = 8<!--n:example--> px). Column 1<!--n:label-->: a corner between straight parts.
The flanks do not turn, so nothing is subtracted and $E = T$. Column 2<!--n:label-->: a corner
where the fiber curves with radius $4\,W$. The flanks turn the same way, so
their turning is subtracted and $E$ is smaller than $T$, but still reaches the
threshold. Column 3<!--n:label-->: a part that curves at a steady rate (radius $2\,W$, with the
curvature changed gradually at both ends). $T$ passes the threshold, but the
flanks turn as fast as the window, so all of its turning is subtracted and $E$ is
close to 0<!--n:analytic (an arc turns at one rate)-->. The last paragraph of the text below the figure relates
its quantities to the code. Drawn by `scripts/make_doc_figures.py`,
which checks the formula for $E$ and the number of kinks found on each line
against the output of `KinkDetector.judge_line`.

**Flanks that turn at different rates**

When the two flanks turn the same way at different rates, the centerline could
be assumed to keep turning at either rate; the rule takes the smaller and
subtracts only its share. If one flank is straight, the smaller rate is 0<!--n:analytic (a straight line does not turn)--> and
nothing is subtracted, as at a corner where a curve ends (Figure 33<!--n:label-->).

![Corners between flanks that curve at different rates](images/kink_flank_rates.png)

Figure 33<!--n:label-->: 2<!--n:count--> synthetic centerlines with a corner of 40<!--n:example-->° (given directly to the
detector, not taken from an image; apparent width $W$ = 8<!--n:example--> px). Left and middle: the
same line, which curves with radius $3\,W$ before the corner and $8\,W$ after it,
both the same way; on the left the centerline is assumed at the front flank's
rate, the larger, which the rule does not use, and in the middle at the back
flank's, the smaller, which it uses. Right: the fiber curves with radius $3\,W$
before the corner and runs straight after it. Where the back flank's rate is
used (middle and right), the assumed centerline is drawn back from the back end,
and $E$ is the angle its tangent makes with the tangent at the front end; drawn
from either end, it gives the same $E$. The window is drawn at the corner
itself; the kink the detector reports (×) lies a little before it. Other colours
and lines mean the same as in Figure 32<!--n:label-->. The
turning of each flank and the angle subtracted, written in the panels, are
computed by `scripts/make_doc_figures.py`, which checks the number of kinks the
detector finds on each line against `KinkDetector.judge_line`.

**Flanks that do not turn evenly**

When another corner lies inside a flank, the flank's rate reads that corner's
turning as if the flank curved evenly all along: the rate is the change of
heading between the flank's two ends divided by its length $f$, and does not see
where in the flank the turning happens. What the rule then subtracts depends on
the other flank:

- **The other flank is straight or turns the other way**: the smaller of the two
  rates, counted in the window's sense, is 0<!--n:analytic (a straight line does not turn)--> or below, nothing is subtracted,
  and the corner keeps all of its turning, as at a corner where a curve ends
  (Figure 33<!--n:label-->, right column).
- **Both flanks hold a corner turning the same way**: both rates are high, the
  smaller is subtracted as if it were a gentle curving of the fiber, and a
  corner between close neighbours of this kind can fall below the threshold
  (Figure 34<!--n:label-->).

Two of the authors of this software marked kinks on the bundled scans,
independently of each other and without seeing the detector's output
([evaluation on particular data](validation.md) §4.19). Of the kinks both of them called clear,
5<!--m:kink_neighbour_flanks.both_same--> have both flanks turning the same way, and the rule finds 4<!--m:kink_neighbour_flanks.both_same_found--> of them
([evaluation on particular data](validation.md) §4.20).

![Corners with neighbouring corners inside their flanks](images/kink_neighbour_corners.png)

Figure 34<!--n:label-->: a synthetic centerline with 3<!--n:count--> corners of 60<!--n:example-->° each, all turning left,
1.25<!--n:example--> W apart, so that a neighbouring corner lies in the middle of each flank and
both flanks hold a corner turning the same way (given directly to the detector,
not taken from an image; apparent width $W$ = 8<!--n:example--> px); the window is at the middle
corner. Colours and lines mean the same as in Figure 32<!--n:label-->. The
turning of each flank and the angle subtracted, written in the panels, are
computed by `scripts/make_doc_figures.py`, which checks the number of kinks the
detector finds on each line against `KinkDetector.judge_line`. The two outer
corners (×) are judged kinks: the outer flank of each is straight, so the
smaller flank rate is almost 0<!--n:approximate zero, no measured value--> and almost nothing is subtracted. Only the
middle corner is not a kink.

**Assuming nothing about the shape of the fiber**

The excess turning compares the window only with that fiber's own turning,
measured just outside it; it assumes nothing about what shape the fiber has.
Where the heading changes at a constant rate across the window and the flanks,
the excess is exactly 0<!--n:analytic (T equals 2c times the flank rate)-->, however the fiber curves elsewhere; where the rate
changes little over the length the rule reads ($2c + 2f$, 3.5<!--x:2 * 0.75 + 2 * 1--> widths), the
excess stays small. A corner between straight arms, on the other hand, keeps all
of its turning. The smoothing, the window and the flanks are all multiples of
$W$, so every fiber is read in units of its own width, whatever the pixel size.

**Calling a bend over the threshold a kink**

The threshold is expressed as the bend's interior angle: the angle on the
inside of the bend, 180<!--n:definition-->° for a straight line and smaller the sharper the bend.
A bend with interior angle $\phi_{\text{max}}$ changes direction by
$180^\circ - \phi_{\text{max}}$, so a bend is a kink when

$$
E \ge 180^\circ - \phi_{\text{max}}
$$

with $\phi_{\text{max}}$ = `kinkangle_deg`, default 150<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg-->°, so by default a kink
needs 30<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kinkangle_deg|180 - v-->° of excess turning. `pipeline.build_stages` converts it to radians for
the detector. The polyline rule used for bundles of format 1.0<!--n:bundle format version--> (§4.6) reads the
same `kinkangle_deg` as an interior-angle threshold. The angle *stored* for a
kink is measured separately, from its arms (see *The angle stored for a kink*
below).

**Following the detector on a real fiber**

The detector (`KinkDetector.judge_line`) works in the order below, followed
here on one fiber of a bundled scan (Figure 35<!--n:label-->):

![The kink rule on one fiber of a bundled scan](images/kink_real_fiber.png)

Figure 35<!--n:label-->: one fiber of the bundled tunicate scan
(`testdata/TunicateACTOCCNF.txt`), analyzed with the default
settings. The last line of each panel title is the code that makes its quantity.

- **Take the centerline and the width** (a, b): the centerline placed in §4.2
  and the apparent width $W$ measured on the same cross-sections. The window is
  then 1.5<!--c:afm_nanofiber_analyzer/kink_detector.py::_CORE_WIDTHS|2 * v--> widths long and each flank one width.
- **Compute the heading** (c): at the corner the heading falls, but not in a
  step, because the probe rounds the corner and the smoothing spreads it
  further. Along the arms the heading wavers by a few degrees.
- **Choose candidate positions** (d): the detector does not know where the
  corners are. It takes as candidates the positions where the curvature
  $|d\theta/ds|$ (how fast the heading changes per length) has a maximum, and
  the maxima of $|T|$, except where a curvature-maximum candidate with at least
  the same excess lies within 0.75<!--c:afm_nanofiber_analyzer/kink_detector.py::_SUPPRESS_WIDTHS--> $W$ (*Finding candidates* below). Panel d
  draws $|T|$ and $E$ at every position, but the detector judges only the
  candidates.
- **Compute the turning and the excess at each candidate** (b, c): at the
  corner of this fiber the flank before it (the left blue band in c) turns
  slightly the other way from the turning in the window, so nothing is
  subtracted, the dashed line in c is level, and $E = T$. A candidate whose
  $|T|$ or $E$ stays below a fixed search floor is dropped, and of candidates
  closer than 0.75<!--c:afm_nanofiber_analyzer/kink_detector.py::_SUPPRESS_WIDTHS--> $W$ only the one with the larger excess is kept (both
  described below).
- **Compare with the threshold** (d): a candidate whose $E$ reaches the
  threshold is a kink, unless it lies within 1.5<!--c:afm_nanofiber_analyzer/kink_detector.py::END_MARGIN_WIDTHS--> $W$ of an end, where bends
  are not judged (§4.4; grey in d). On this fiber only the corner reaches the
  threshold; elsewhere $|T|$ stays far below it.

In the code, `_heading_profile` resamples, differences and smooths the heading,
and `excess_profile` evaluates $T$ and $E$ at any position. Near an end the
flank interval is cut short but still divided by $f$, so the
flank rate reads low there and less is subtracted. The flank is cut not at the
end of the centerline itself but at the first and last points where the heading
was computed ($s_0$ and $s_1$ in "How the arm angle is computed" below). The
heading is the direction between neighbouring points taken every
0.5<!--c:afm_nanofiber_analyzer/kink_detector.py::_HEADING_STEP_PX--> px along the centerline, placed at their midpoint, so the first point lies
0.25<!--x:0.5 / 2--> px inside the start and the last 0.25–0.75<!--x:[0.5 / 2, 0.5 * 1.5]--> px inside the far end. Call
this distance from the end $\delta$ ($0.25 \le \delta < 0.75$ px). The distance from the
bend's centre to the outer end of a flank is $c + f = 1.75\,W$, and bends within $1.5\,W$ of an end are not judged
(§4.4), so of the judged bends only those $1.5\,W$ to $1.75\,W + \delta$ from an end are
affected. A flank is cut by at most $0.25\,W + \delta$, and the cut flank's rate reads
low by that length's fraction of $f$ ($= W$). The fraction is at most
$(0.25\,W + \delta)/W = 1/4 + \delta/W$, about $1/4$ when $W$ is much larger than
$\delta$. Subtracting less makes $E$ larger by as much, so a bend in this range can
be judged a kink more readily than a bend of the same shape far from the end.

Bends are searched for not at the threshold but down to a fixed **search
floor** $F$ of excess turning: `_SEARCH_FLOOR_DEG` = 10<!--c:afm_nanofiber_analyzer/kink_detector.py::_SEARCH_FLOOR_DEG-->°, or the
threshold's excess when that is lower (`search`). A
position $p$ is kept as a bend only when all of the following hold:

- it lies at least $c$ from both ends. Closer to an end the window runs off the
  centerline and $T$ cannot be computed (the $1.5\,W$ of §4.4 is the range,
  among the bends that can be computed, that is judged);
- $|T(p)|$ reaches $F$. $E$ never exceeds $|T|$, so this condition
  follows automatically from the next one; it is listed because the code
  checks it too. `excess_at` computes $T$ and $E$ together and then compares
  $|T|$ with $F$ before $E$, and the maxima of $|T|$ itself (described in
  "Finding candidates" below) are taken as candidates only when they reach
  $F$, so there the condition narrows the candidates before $E$ is
  computed;
- $E(p)$ reaches $F$.

A kept bend is a **kink** when $E(p)$ reaches both the threshold and the noise
floor (described in "Scale and the noise floor" below; by default no noise
floor is used, it is 0<!--c:afm_nanofiber_analyzer/kink_detector.py::NOISE_SIGMAS-->). The others are discarded. The depth of the
search still matters: $F$ also sets the curvature floor of *Finding candidates*
below, so a lower $F$ admits more candidates, and which candidate stands for a
bend above the threshold can change with it.

The threshold is $\pi - \phi_{\text{max}}$ in radians (`turn_threshold`):

```python
# source: afm_nanofiber_analyzer/kink_detector.py::_CORE_WIDTHS, _FLANK_WIDTHS, _HEADING_SIGMA_WIDTHS
# Half the length of the window, c (in multiples of W)
_CORE_WIDTHS = 0.75
# The length of each flank, f (in multiples of W)
_FLANK_WIDTHS = 1.0
# The standard deviation of the Gaussian that smooths the heading (in multiples of W)
_HEADING_SIGMA_WIDTHS = 0.25
```

```python
# source: afm_nanofiber_analyzer/kink_detector.py::_heading_profile
# Drop the points that coincide with the previous one
seg = np.hypot(np.diff(x), np.diff(y))
keep = np.concatenate([[True], seg > 1e-9])
# Which point of the original centerline each kept point is
orig = np.nonzero(keep)[0]
x, y = x[keep], y[keep]
if x.size < 2:
    return None
# The arc length up to each point
s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
length = float(s[-1])
# Resample the points at equal arc-length steps
su = np.arange(0.0, length + 1e-9, _HEADING_STEP_PX)
if su.size < 2:
    return None
# np.interp joins the coordinates of the points at arc lengths s by straight lines and reads the value at arc lengths su
xu = np.interp(su, s, x)
yu = np.interp(su, s, y)
# The heading between neighbouring points (unwrapped so it does not jump at a full turn)
theta = np.unwrap(np.arctan2(np.diff(yu), np.diff(xu)))
# Each heading sits halfway between its two points
sm = su[:-1] + 0.5 * _HEADING_STEP_PX
# Smooth the heading with the Gaussian
heading = _smooth_extrapolated(
    theta, _HEADING_SIGMA_WIDTHS * width / _HEADING_STEP_PX,
)
return orig, s, length, sm, heading
```

```python
# source: afm_nanofiber_analyzer/kink_detector.py::KinkDetector.judge_line
width = float(width_px)
# Half the window length c, and the flank length f
c = _CORE_WIDTHS * width
f = _FLANK_WIDTHS * width
# The smoothed heading at points resampled by arc length
profile = _heading_profile(x, y, width)
# Omitted: judge nothing when no heading could be found
...
# The arc length s of each point and its index orig on the original centerline, the centerline's length, the positions sm of the headings and the smoothed heading there. The position s of the text is sm
orig, s, length, sm, heading = profile
# Omitted: judge nothing on a centerline too short, and find the arc-length ranges of the bridges (§4.4)
...
# The threshold as an excess turning, and the search floor F
turn_threshold = max(np.pi - float(self.threshold_angle_from_decomposed_indices), 0.0)
search = min(np.radians(_SEARCH_FLOOR_DEG), turn_threshold)
# The curvature, and the lowest curvature taken as a candidate. np.gradient differentiates the heading by arc length (away from the ends, the difference of the previous and next points divided by twice the step)
curvature = np.abs(np.gradient(heading, _HEADING_STEP_PX))
curvature_floor = _CURVATURE_FLOOR_FRAC * search / (2.0 * c)
# Candidates closer than this are taken as one bend
radius = _SUPPRESS_WIDTHS * width
# The turning T of the window at p, and the excess turning E
def excess_profile(p: NDArray) -> Tuple[NDArray, NDArray]:
    # The turning T of the window. np.interp joins the headings at the positions sm by straight lines and reads the value at the position given (beyond sm, the value at the end)
    core = np.interp(p + c, sm, heading) - np.interp(p - c, sm, heading)
    sense = np.sign(core)
    # The turning rate of each flank (a flank cut short by the end of the centerline is still divided by f)
    left = (np.interp(p - c, sm, heading)
            - np.interp(np.maximum(sm[0], p - c - f), sm, heading)) / f
    right = (np.interp(np.minimum(sm[-1], p + c + f), sm, heading)
             - np.interp(p + c, sm, heading)) / f
    # The smaller of the two rates, counted in the sense of the bend (zero if negative)
    background = np.maximum(0.0, np.minimum(sense * left, sense * right))
    # E is |T| less the turning at that rate over the length of the window
    return core, np.abs(core) - 2.0 * c * background
# The positions at least c from both ends
grid = sm[(sm >= c) & (sm <= length - c)]
# Omitted: compute the noise floor (not used by default)
...
# The kink level: the larger of the threshold and the noise floor
kink_level = max(turn_threshold, floor)
# The excess turning at p, or None when p fails a condition
def excess_at(p: float) -> Optional[float]:
    # At least c from both ends
    if p < c or p > length - c:
        return None
    core, excess = excess_profile(np.array([p]))
    # |T| at least F
    if abs(float(core[0])) < search:
        return None
    excess = float(excess[0])
    # E at least F
    return excess if excess >= search else None
```

```python
# source: afm_nanofiber_analyzer/kink_detector.py::_SEARCH_FLOOR_DEG
# The search floor F (degrees)
_SEARCH_FLOOR_DEG = 10.0
```

In the code, `self.threshold_angle_from_decomposed_indices` is `kinkangle_deg`
converted to radians (passed by `pipeline.build_stages`). Its name is that of an
argument of the polyline rule of §4.6, but here it makes the excess threshold
180<!--n:definition-->° − `kinkangle_deg` (`turn_threshold`). `_smooth_extrapolated` extends both
ends of the heading sequence by straight lines before the Gaussian smoothing.
Padding with the end value would let the smoothing pull the end values toward
the inner ones; extending by straight lines leaves a straight end unchanged by
the smoothing. `_SUPPRESS_WIDTHS` ($0.75\,W$) is the
distance within which two candidates count as the same bend in "Finding
candidates" below.

#### Finding candidates

$E$ is evaluated only at candidate positions, which are of two kinds:

- **Curvature maxima.** The curvature $|d\theta/ds|$ is how fast the heading
  changes per unit length. Its maxima are candidates when they reach a floor: half the mean curvature that a bend exactly at the search floor has
  across the window, $0.5 \times F / (2c)$
  (`_CURVATURE_FLOOR_FRAC` = 0.5<!--c:afm_nanofiber_analyzer/kink_detector.py::_CURVATURE_FLOOR_FRAC-->).
- **Maxima of $|T|$ itself**, added wherever no candidate accepted from the
  curvature maxima above, with an excess at least as large, lies within $0.75\,W$. A corner whose curvature peak is split in two by noise, or whose
  turning runs straight into a curve, has no single curvature maximum at its
  centre. They are searched on the samples at least $c$ from both ends (`grid`).
  Only a stronger curvature-maximum candidate shuts one out: were any accepted
  candidate nearby enough, a weak curvature maximum beside a corner, which the
  low search floor accepts, would shut out the corner's own maximum of $|T|$
  and leave the bend to be judged at the weaker position, so which position
  stands for the corner would depend on $F$.

Candidates closer than $0.75\,W$ are one bend. Candidates are taken in
decreasing order of excess, so of such a group the one with the largest excess
is kept:

```python
# source: afm_nanofiber_analyzer/kink_detector.py::KinkDetector.judge_line
# First kind of candidate: the curvature maxima at or above the curvature floor
fine: List[Tuple[float, float]] = []
for i in range(1, curvature.size - 1):
    if (curvature[i] >= curvature[i - 1] and curvature[i] > curvature[i + 1]
            and curvature[i] >= curvature_floor):
        excess = excess_at(float(sm[i]))
        if excess is not None:
            fine.append((excess, float(sm[i])))
# Second kind: the maxima of |T|, except where a curvature candidate with at least the same excess is near
coarse: List[Tuple[float, float]] = []
if grid.size >= 3:
    # |T| at each position at least c from both ends
    window_turn = np.abs(np.interp(grid + c, sm, heading)
                         - np.interp(grid - c, sm, heading))
    for i in range(1, grid.size - 1):
        if (window_turn[i] >= window_turn[i - 1]
                and window_turn[i] > window_turn[i + 1]
                and window_turn[i] >= search):
            p = float(grid[i])
            excess = excess_at(p)
            if excess is not None and all(
                    abs(p - q) > radius or e < excess for e, q in fine):
                coarse.append((excess, p))
# In order of falling excess, keep a candidate only if it is farther than radius from every one kept
kept: List[Tuple[float, float]] = []
for excess, p in sorted(fine + coarse, key=lambda t: -t[0]):
    if all(abs(p - q) > radius for _, q in kept):
        kept.append((excess, p))
```

#### The angle stored for a kink

The angle does not decide whether a bend is a kink — $E$ does — so a stored
angle is not guaranteed to lie at or below `kinkangle_deg`.

The value stored in the bundle as a kink's angle (`ka`) is not 180<!--n:definition-->° minus the
excess but the interior angle between the two parts of the line on either side
of the bend (called **arms** in this section) (`KinkDetector.judge_line`). Each arm's direction is the
mean heading over a stretch 1<!--c:afm_nanofiber_analyzer/kink_detector.py::_ARM_LENGTH_WIDTHS--> $W$ long, starting $W/2$ beyond the bend (outside
the range over which the probe rounds the bend) and cut short at the next bend,
so that the turning of a nearby next bend (for example the second bend of a jog,
where two bends turn back against each other to form a step) does not enter the
arm's direction (Figure 36<!--n:label-->). The excess the bend was judged by is stored beside the
angle too (§4.5).

![Two bends forming a step, and the arms of the first one](images/kink_arms.png)

Figure 36<!--n:label-->: a synthetic centerline whose 2<!--n:count--> bends of 45<!--n:example-->° each form a step (a line
given directly to the detector, not taken from an image; apparent width $W$ =
8<!--n:example--> px, bends $1.375\,W$ apart). Blue is the left arm of the first bend and orange
its right arm, cut short before the second bend ($p_{\text{next}} - g$). The
dotted line is the right arm without the cut. Without the cut the second bend's
turning enters the arm's direction, and the angle reads larger (shallower) than
the corner drawn. The interior angle of the corner drawn, the stored angle, and
the angle without the cut are shown above the figure. Drawn by
`scripts/make_doc_figures.py`, which checks the angle read from the arms against
the angle `KinkDetector.judge_line` stores.

**How the arm angle is computed.** For a bend at arc position $p$ on the
centerline, with $g = 0.5\,W$ (`_ARM_GAP_WIDTHS`) and
$a = 1.0\,W$ (`_ARM_LENGTH_WIDTHS`), the two arms are the arc intervals

$$
A_{\text{L}} = \bigl[\max(s_0,\ p - g - a,\ p_{\text{prev}} + g),\ p - g\bigr],
\qquad
A_{\text{R}} = \bigl[p + g,\ \min(s_1,\ p + g + a,\ p_{\text{next}} - g)\bigr]
$$

where:

- $s_0$ and $s_1$ are the positions of the first and last heading samples
  (0.25<!--x:0.5 / 2--> px from the start, and 0.25–0.75<!--x:[0.5 / 2, 0.5 * 1.5]--> px from the end);
- $p_{\text{prev}}$ and $p_{\text{next}}$ are the nearest of the bends left after
  candidates were merged into one whose excess reaches the kink level
  (including those next to an end that are not judged), and are left out when
  there is none. A bend below the kink level does not cut an arm.

Each arm's direction $\bar\theta$ is the mean of the smoothed heading sampled at
16<!--n:literal in the quoted code--> evenly spaced points of its interval, and the interior angle is

$$
\phi = \max\bigl(0,\ \pi - |\bar\theta_{\text{R}} - \bar\theta_{\text{L}}|\bigr)
$$

When either interval is shorter than $0.25\,W$ (`_ARM_MIN_WIDTHS`) — two bends
too close together to leave an arm between them — $\phi = \pi - E$ is stored
instead, so `ka` mixes angles of two kinds: those read from the arms and those
equal to $\pi - E$. No flag records which; but each kink's excess $E$ is stored
alongside as `ke`, so whether `ka` equals $\pi - $`ke` tells. The angle is then clipped to $[10^{-6},\ \pi - 10^{-6}]$ rad and
written to `ka` in radians. The bend is placed at the centerline point nearest
to $p$ in arc length, and the kink position (`kp`) records the skeleton pixel
corresponding to that point; when two bends fall on the same point, the one with
the larger excess is kept.

The two arms' directions differ by the bend's own turning and also by the
fiber's own turning between the arm centres, which lie $2\,W$ apart when
neither arm is cut short; nothing is subtracted for the latter. On a fiber that
curves at radius $R$ around the bend, $\phi$ is therefore sharper than the angle
between the tangents at the bend by about $2W/R$ rad where the fiber curves the
same way as the bend, and blunter by as much where it curves the opposite way
(measured in [Evaluation on particular data](validation.md) §4.5).

`measure.compute_fiber_stats` converts the angles to degrees
(`FiberStats.kink_angles_deg`), which is what the fiber CSV holds. The kinks
along a fiber are distinct defect events, not repeated measurements of one
fiber property, so no per-fiber value is formed from their angles. GUI03 (the
window that pools fiber values from many images and compares groups) does not
compare kink angles.

```python
# source: afm_nanofiber_analyzer/kink_detector.py::_ARM_GAP_WIDTHS, _ARM_LENGTH_WIDTHS, _ARM_MIN_WIDTHS
# The gap g between the bend and an arm (in multiples of W)
_ARM_GAP_WIDTHS = 0.5
# The arm length a (in multiples of W)
_ARM_LENGTH_WIDTHS = 1.0
# The shortest arm (in multiples of W)
_ARM_MIN_WIDTHS = 0.25
```

```python
# source: afm_nanofiber_analyzer/kink_detector.py::_arm_interior_angle
# The gap g and the arm length a
gap = _ARM_GAP_WIDTHS * width
arm = _ARM_LENGTH_WIDTHS * width
# Left arm: cut at the first heading point and at g past the previous bend
left_lo = max(float(sm[0]), p - gap - arm)
if prev_bend is not None:
    left_lo = max(left_lo, prev_bend + gap)
left_hi = p - gap
# Right arm: cut at the last heading point and at g before the next bend
right_lo = p + gap
right_hi = min(float(sm[-1]), p + gap + arm)
if next_bend is not None:
    right_hi = min(right_hi, next_bend - gap)
# No angle when either arm is too short
shortest = _ARM_MIN_WIDTHS * width
if left_hi - left_lo < shortest or right_hi - right_lo < shortest:
    return float("nan")
# The arm's heading: the mean of the headings read at equally spaced points in it
def mean_heading(lo: float, hi: float) -> float:
    return float(np.mean(np.interp(np.linspace(lo, hi, 16), sm, heading)))
# The interior angle φ
turn = abs(mean_heading(right_lo, right_hi) - mean_heading(left_lo, left_hi))
return max(np.pi - turn, 0.0)
```

```python
# source: afm_nanofiber_analyzer/kink_detector.py::KinkDetector.judge_line
# §4.4: the stretch near each end that is not judged
margin = END_MARGIN_WIDTHS * width
# The bends that bound arms: every kept bend that reaches the kink level
positions = sorted(q for e, q in kept if e >= kink_level)
# Omitted: prepare the result lists
...
for excess, p in kept:
    # The centerline point nearest p in arc length
    index = int(orig[int(np.argmin(np.abs(s - p)))])
    # When two bends fall on one point, keep the one seen first (the larger excess)
    if index in taken:
        continue
    taken.add(index)
    # A bend below the kink level is kept nowhere
    if excess < kink_level:
        continue
    # §4.4: a bend near an end is not judged
    if not margin <= p <= length - margin:
        unjudged.append((index, UNJUDGED_NEAR_END))
    # §4.4: a bend whose window meets a bridge is not judged unless that was chosen
    elif not judge_bridges and any(
            a <= p + c and b >= p - c for a, b in bridges):
        unjudged.append((index, UNJUDGED_AT_BRIDGE))
    else:
        # Otherwise a kink: take the arms up to the nearest bounding bends and store their interior angle
        before = [q for q in positions if q < p]
        after = [q for q in positions if q > p]
        angle = _arm_interior_angle(
            sm, heading, p, width,
            max(before) if before else None,
            min(after) if after else None,
        )
        # Without arms, store π − E
        if not np.isfinite(angle):
            angle = np.pi - excess
        kinks.append((index, angle, excess))
# Order by centerline point
kinks.sort()
unjudged.sort()
# Clip the angles to just inside zero and π
def columns(bends):
    indices = np.array([k for k, _, _ in bends], dtype=np.intp)
    angles = np.clip(
        np.array([a for _, a, _ in bends], dtype=np.float64),
        _MIN_INTERIOR_ANGLE, np.pi - _MIN_INTERIOR_ANGLE,
    )
    return indices, angles, np.array([e for _, _, e in bends], dtype=np.float64)
kink_indices, kink_angles, kink_excess = columns(kinks)
```

A bend below the kink level is not kept anywhere, and is not reported as
unjudged either.

```python
# source: afm_nanofiber_analyzer/measure.py::compute_fiber_stats
# Convert the angles from radians to degrees
angles = tuple(float(np.degrees(a)) for a in f.kink_angles)
```

#### Scale and the noise floor

Every length in the rule is a multiple of $W$, which is also the
resolution of the image. The probe spreads each fiber over about $W$, so a
corner occupies about $W$ of the centerline however sharply the fiber turned,
and two bends much closer than that cannot be told apart. Every length of the
rule is a multiple of $W$, so as long as $W$ is resolved the same fibers
scanned at another pixel size are judged at the same scale. The same does not
hold for the probe: $W$ includes the probe's broadening (§4.2), so the same
fibers scanned with a blunter probe have a larger $W$, every length of the rule
spans more of the fiber, and kink results from scans taken with different
probes are not judged at the same scale even at the same pixel size. How many widths
each length is, however, does not follow uniquely from theory; the values are
empirical, checked against the **visual reference** (clear kinks marked by an AI
coding agent on the height images of the bundled scans;
[Evaluation on particular data](validation.md) §4.4).

Fixed in pixels rather than in multiples of $W$ are:

- lengths inside the procedure that measures $W$: the range over which a
  cross-section is first read (±12<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_SEARCH_PX--> px from the track) and the limit to which
  that range is widened (±96<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_SEARCH_MAX_PX--> px; how far it is widened below that limit is
  set by $W$, §4.2 step 1<!--n:label-->), the fallback used when
  $W$ cannot be measured, `centerline.FALLBACK_WIDTH_PX` (8<!--c:afm_nanofiber_analyzer/centerline.py::FALLBACK_WIDTH_PX--> px), and others;
- the sampling steps: 0.25<!--c:afm_nanofiber_analyzer/centerline.py::_WIDTH_STEP_PX--> px across a cross-section, 0.5<!--c:afm_nanofiber_analyzer/kink_detector.py::_HEADING_STEP_PX--> px along the heading.

`kink_decompose_px` is not used by this rule; only the polyline rule for format
1.0<!--n:bundle format version--> bundles uses it (§4.6).

**A per-centerline noise floor (off by default).** A noise floor is the size a
value can reach from noise alone. A per-centerline noise floor is implemented
(`NOISE_SIGMAS`, `KinkJudgement.noise_excess`): the spread of the excess turning
along the whole centerline, taken as 1.4826<!--n:literal in KinkDetector.judge_line; MAD to Gaussian standard deviation--> times the median absolute deviation
(the median of the absolute deviations from the median; for normally distributed
values this equals the standard deviation), which a bend's excess would then
have to exceed `NOISE_SIGMAS` times over. It is **off** by default
(`NOISE_SIGMAS` = 0<!--c:afm_nanofiber_analyzer/kink_detector.py::NOISE_SIGMAS-->); why is in [Evaluation on particular data](validation.md) §4.7.

### 4.4 Bends next to an end are shown, not judged

Even when its excess turning reaches the threshold, a bend whose centre lies
within $1.5\,W$ of an end of the centerline is **not judged** (not counted as a
kink), for two reasons:

- Within $1.5\,W$ of an end, the end-side arm of the stored angle (the stretch
  1.0<!--c:afm_nanofiber_analyzer/kink_detector.py::_ARM_LENGTH_WIDTHS--> $W$ long starting 0.5<!--c:afm_nanofiber_analyzer/kink_detector.py::_ARM_GAP_WIDTHS--> $W$ beyond the bend; *The angle stored for a
  kink* in §4.3) is cut short by the end of the centerline.
- A track end is either a real fiber end or a cut that `imp_tools.remove_bp`
  made at a crossing (§4.1), and at a cut the centerline can bend with the
  junction's skirt.

The margin of $1.5\,W$ is an empirical choice
([Evaluation on particular data](validation.md) §4.9).

Such a bend is not dropped silently. `KinkDetector.kinks_on_line` returns it
separately, the bundle stores it separately too (`up`), it reaches each
fiber as `Fiber.unjudged_indices`, and GUI04 draws it as a grey hollow circle,
so "reached the threshold but not judged because it lies next to an end" stays
distinguishable from "below the threshold", which is not stored.
Kink counts, densities and angles, in GUI04's fiber table and in the CSV alike,
are computed from judged kinks only and never include such a bend. The number of
bends not judged is reported separately from the kinks, in the `unjudged`
column of GUI04's fiber table and the `unjudged_count` column of the CSV.

In GUI04, when fibers are connected and when the height filter is applied, the
rebuilt fibers go through the same rule again. The height filter is GUI04's
function that takes from a fiber only the parts whose height lies in a chosen
range (`fiber_connector.filter_fibers_by_height`). Once a reconnected fibril
bridges the cut, the bend is no longer next to an end and it is judged;
conversely the height filter cuts fibers, so a bend next to one of its new ends
stops being judged.

A reconnected fibril also has bridges: the straight segments the connector
draws across the gaps between its fragments, where no fiber was observed
(`afm_nanofiber_analyzer/fiber_connector.py`). Their corners are made by the connection rather than seen
in the image, so whether a bend whose window reaches a bridge is judged is the
user's choice, saved with the connection (`ConnectParams.judge_bridge_kinks`,
on by default). When it is off, such a bend is returned unjudged with the
reason `UNJUDGED_AT_BRIDGE`; the reason of each unjudged bend is in
`KinkJudgement.unjudged_reasons`. GUI04 draws a bend left unjudged at a bridge
(the `bridges` test in the excerpt above) as a magenta hollow diamond. A bundle never
holds such a bend, because the analysis that writes it does not connect
fragments. Bridges exist only in fibers built by joining fragments. Which
fragments are joined, and in what order (the connection plan), is decided by
GUI04's automatic or manual connection, and GUI04 builds the fibers from it.
Saving writes the plan to `<stem>_connect.json`, from which GUI03 and
`afm_nanofiber_analyzer/measure.py` rebuild the same fibers without searching again
(`measure.curate_fibers`). Whether or not bridge bends are judged, the
bridges are left out of the length a kink density divides by
([GUI04 fiber measurements](gui04_measurements.md) §3.9).

### 4.5 The threshold is carried with the results

The kink parameters are written into the bundle as the settings of the analysis
(`params`), and `bundle_schema.kink_params_from_meta` reads them back later.
(`afm_nanofiber_analyzer.measure` reads them when it opens a bundle and passes them to
`fiber_tracking_image.FiberTrackingImage`.) When kinks are recomputed after a
bundle is opened, `kinkangle_deg` is the analysis field acted on, and it has to
be: anything that recomputes kinks on a track the
bundle does not contain — a fiber reconnected across a crossing, part of a fiber
cut out by the height filter — must apply the same rule that produced the
stored kink points, and the bundle is the only place that rule travels together
with the arrays it explains. `kink_decompose_px` is read back too, but only a
bundle of format 1.0<!--n:bundle format version--> uses it (§4.6).

They are deliberately **not** read from the `_param.json` sidecar. That file is
the analysis *input* and stays editable afterwards, so reading it would let an
edit change a reconnected fiber's kinks with no re-analysis.

The bundle also stores, beside each kink's angle `ka`, the excess turning it
was judged by (`ke`, `KinkJudgement.kink_excess`). The angle is the geometry
of the bend and the excess is the quantity the rule tested; keeping both means
a kink can be audited against the threshold without re-running the rule.

### 4.6 The polyline rule of format 1.0 bundles

The kinks of a bundle of format 1.0<!--n:bundle format version--> are judged by a polyline rule, on the
skeleton track. `KinkDetector._binary_decompose_simple` reduces the track to a
polyline by the **Douglas–Peucker** idea (Douglas and Peucker, 1973<!--n:citation-->,
*Cartographica* 10<!--n:citation-->(2<!--n:citation-->), 112–122<!--n:citation-->), inserting a vertex wherever a track
point lies at least `kink_decompose_px` (default 3.0<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kink_decompose_px--> px) from its chord, and
`KinkDetector._detect_kink_from_decomposed_indices` keeps a vertex whose
interior angle $\phi$ is at most `kinkangle_deg` and whose distance below
straight, $\pi - \phi$, exceeds the angular error that the vertex position's
error produces:

$$
\pi - \phi > \frac{2d}{\min(A_{\text{prev}},\, A_{\text{next}})}
$$

Here $d$ is `kink_decompose_px`, and $A_{\text{prev}}$ and $A_{\text{next}}$ are the
lengths of the edges before and after the vertex (its arms here). The
simplification locates a vertex only to within $d$, and a vertex displaced by
$d$ tilts an arm of length $A$ by about $d/A$ radians. A vertex has an arm on
each side, so the interior angle moves by about $2d/A$; the right-hand side is
that error.

Figures 37<!--n:label--> and 38<!--n:label--> apply the rule to a synthetic skeleton track: Figure 37<!--n:label-->
shows the simplification one vertex at a time, and Figure 38<!--n:label--> the test at each
interior vertex.

![How a skeleton track is simplified to a polyline](images/polyline_steps.png)

Figure 37<!--n:label-->: a synthetic skeleton track (grey pixels), thinned from a band along a
path made of a short hook at one end, a straight run, an arc of radius 18<!--n:example--> px, a
straight run, a corner and a straight run, and traced by the steps of §4.1, reduced to
a polyline by `KinkDetector._binary_decompose_simple`. An index is a pixel's position
along the track, counted from 0<!--n:definition-->. Each panel inserts one vertex: the thick blue
line is the chord tested, the orange dot the pixel farthest from it, and the orange
line that pixel's distance to the chord. The last panel is the polyline on which every
chord's farthest pixel lies closer than `kink_decompose_px` (3<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.kink_decompose_px--> px); the orange
labels give each chord's distance to its farthest pixel. (Drawn by
`scripts/make_doc_figures.py`, which checks the steps against the vertices the
function returns.)

![The test at each interior vertex of the polyline](images/polyline_angles.png)

Figure 38<!--n:label-->: the test at each interior vertex of the polyline of Figure 37<!--n:label-->
(`KinkDetector._detect_kink_from_decomposed_indices`). The arcs mark each vertex's
interior angle $\phi$, and the list on the right gives each vertex's $\phi$,
$180^\circ - \phi$, $2d/A$ and verdict, where $A$ is the shorter of the two edges
(arms) at the vertex, $\min(A_{\text{prev}},\, A_{\text{next}})$. Kinks are drawn in
red. The arc carries two vertices: one is reported as a kink, and the other is
dropped because its $\phi$ is larger than `kinkangle_deg`. The vertex of the short
hook at the end has $\phi$ at most `kinkangle_deg`, but its shorter arm is short, so
$180^\circ - \phi$ does not exceed $2d/A$ and the vertex is dropped. (Drawn by
`scripts/make_doc_figures.py`, which checks the verdicts against
`KinkDetector.kinks_and_decomposed_from_track` and fails to build when what is said
here no longer holds.)

That rule has no scale beyond a pixel tolerance, so it can split a smooth arc
into vertices and report them as kinks, and because it judges the skeleton it
can also report the staircase and the swings at wide spots, which are bends the
fiber does not have. A 1.0<!--n:bundle format version-->
bundle keeps its skeleton track and stored kinks until it is re-analyzed
(`bundle_schema.centerline_from_meta`), and a fibril reconnected in it is judged
by that rule (`KinkDetector.kinks_and_decomposed_from_track`), so one image
never carries kinks from two rules.

`KinkDetector._binary_decompose_simple` builds the polyline and
`KinkDetector._detect_kink_from_decomposed_indices` tests each interior vertex:

```python
# source: afm_nanofiber_analyzer/kink_detector.py::KinkDetector._binary_decompose_simple
# The polyline starts from the two end points
decomposed_indices = [0, n_pts - 1]
updated = True
# Repeat until no vertex is added
while updated:
    updated = False
    # For each chord between neighbouring vertices
    for n, (i, j) in enumerate(zip(decomposed_indices[:-1], decomposed_indices[1:])):
        # Skip a chord with no track point between its ends
        if j - i < 2:
            continue
        ax = cx[i]; ay = cy[i]
        bx = cx[j]; by = cy[j]
        abx = bx - ax
        aby = by - ay
        # The chord length
        length_ab = (abx * abx + aby * aby) ** 0.5
        if length_ab == 0.0:
            continue
        # The distance of the track points between the chord's ends from the line through it
        xs = cx[i + 1:j]
        ys = cy[i + 1:j]
        dist = np.abs(abx * (ys - ay) - aby * (xs - ax)) / length_ab
        # The farthest point
        k = int(dist.argmax())
        farthest_distance = dist[k]
        if farthest_distance == 0:
            continue
        # At least threshold_distance (kink_decompose_px) away: add a vertex there and start again from the first chord
        elif farthest_distance >= threshold_distance:
            added_indices = [k + i + 1]
            decomposed_indices = decomposed_indices[:n + 1] + added_indices + decomposed_indices[n + 1:]
            updated = True
            break
```

```python
# source: afm_nanofiber_analyzer/kink_detector.py::KinkDetector._detect_kink_from_decomposed_indices
# The vectors from each inner vertex to the previous and the next vertex
v1x = cx[prev_idx] - cx[mid_idx]
v1y = cy[prev_idx] - cy[mid_idx]
v2x = cx[next_idx] - cx[mid_idx]
v2y = cy[next_idx] - cy[mid_idx]
# The angle between them is the vertex's interior angle φ
dot = v1x * v2x + v1y * v2y
norm1 = np.sqrt(v1x ** 2 + v1y ** 2)
norm2 = np.sqrt(v2x ** 2 + v2y ** 2)
angles = np.arccos(dot / (norm1 * norm2))
# Those with an interior angle at most threshold_angle (kinkangle_deg)
mask = angles <= threshold_angle
# The shorter arm A
arm = np.minimum(norm1, norm2)
# The angle error that the vertex position error causes (the right-hand side of the formula). np.errstate silences the division warning where arm is zero (np.where makes those infinite)
with np.errstate(divide="ignore", invalid="ignore"):
    angular_error = np.where(arm > 0.0,
                             2.0 * self.threshold_distance / arm,
                             np.inf)
# Keep those whose departure from straight, π − φ, exceeds that error
mask &= (np.pi - angles) > angular_error
return mid_idx[mask], angles[mask]
```

---

## 5. What these stages deliberately do not do

Everything above produces images (the corrected heights, the mask, the
skeleton) and lists of points (endpoints, branch points, kinks). Turning them
into numbers happens elsewhere, and keeping the boundary sharp is what lets a
measurement be redone without re-analysing an image:

- **Per-fiber measurement** — contour length, height statistics, straightness,
  curvature, kink density — lives in `afm_nanofiber_analyzer/measure.py`, shared by GUI03, GUI04,
  and `cli.py measure`. It reads every fiber along the centerline of §4.2 (along
  the skeleton track for a format 1.0<!--n:bundle format version--> bundle, as the table in §4.2 shows),
  which `fiber_tracking_image.FiberTrackingImage` rebuilds from the stored
  skeleton and heights when a bundle is opened. Two of its definitions are
  matched to the cutting of §4.1 and the judged range of §4.4:
  - **Height statistics**: taken over the crest heights of §4.2, leaving out the
    last $W$ at an end that is a cut rather than a fiber end
    (`measure.height_sample_mask`): §4.1 clears only
    a 3<!--c:afm_nanofiber_analyzer/imp_tools.py::remove_bp(remove_size)|2 * v + 1-->×3<!--c:afm_nanofiber_analyzer/imp_tools.py::remove_bp(remove_size)|2 * v + 1--> neighbourhood around a branch point, while the other fiber's skirt at
    a crossing extends past it, so the samples near a cut are partly the other
    fiber's height. On the test inputs the height at a cut end was raised above
    the fiber's own height and fell back within about one width
    ([Evaluation on particular data](validation.md) §4.11). The median is barely
    affected, but the maximum picks up the height of the crossing. Heights that the step joining
    fibers (GUI04's connection of fragments cut at a crossing) interpolated to
    fill the gap between two fragments are left out too, because they are not
    measurements of the image.
  - **Kink density** (`measure.fiber_kink_density`): divided by the **judged**
    length, the contour less $1.5\,W$ at each end, because §4.4 judges nothing
    closer to an end than that; dividing by the whole contour would read low by
    the unjudged length at both ends, and the more so the shorter the fiber.
    A connected fibril's bridges, where no fiber was observed, are left out of
    that length too (§4.4).
- **Reconnecting fragments** split at crossings lives in
  `afm_nanofiber_analyzer/fiber_connector.py`, and only GUI04 runs the search; other readers apply
  the chains that search recorded.
- **Manual exclusions** live in `afm_nanofiber_analyzer/fiber_selection.py`.
- **The pixel size** enters only at measurement time, and every stage above is
  pixel-based (the exception is ridge recovery; see the table under
  "Conventions used throughout" and §2.6), which is why a stage
  parameter means the same thing regardless of whether the scan size was
  recorded. The other side of that choice is that the same parameter file acts
  at a different physical scale on every scan size — on a scan 1024<!--n:example--> pixels on
  a side, a 12<!--c:afm_nanofiber_analyzer/pipeline.py::ProcParams.spur_length--> px spur limit is about 23<!--x:12 * 2000 / 1024--> nm for a 2<!--n:example--> µm scan range and about
  117<!--x:12 * 10000 / 1024--> nm for a 10<!--n:example--> µm one. The bundle records the settings the analysis ran
  with (`bundle_schema.PARAMS_KEY`) and the scan size
  (`bundle_schema.SPATIAL_CALIBRATION_KEY`), so what each pixel
  setting amounted to in nanometres can be computed from it. When images of
  different scan ranges are compared, this is how two bundles can be checked
  for whether their stage settings meant the same physical length.
  Note also that the ratio of the Y to the X pixel size that centerline
  placement and kink judgement use (same table) is taken as 1<!--n:definition--> when no scan
  range is recorded, so on a scan whose X and Y pixel sizes differ, the
  centerline and the kinks can change with whether the scan range was recorded.

## 6. Reproducing a result

Reproducing a number this software reports takes the original measurement
file and three records:

| Record | What it holds |
|---|---|
| `<input_stem>_param.json` | Every `ProcParams` field the analysis ran with. It is the input read when the analysis is run again; field names are frozen, so an old file still loads. It can be edited after the analysis, so the record of the values the analysis used is the copy inside the bundle (§4.5). |
| `<input_stem>.b2z` | The stage outputs (images and point lists), the bundle format version, the centerline the kinks were judged on (from format 1.2<!--n:bundle format version-->), the scan size and its source, the range of scan lines when only some were analysed (set by GUI01's scan-line range or `cli.py process --rows`), and the parameters the analysis ran with. It also records the original file's name, its SHA-256 hash and how it was read, so a file used for re-analysis can be checked to be the same one. |
| The software version | Recorded in the bundle. `CHANGELOG.md` states explicitly whenever a change moves the numbers. |

The versions of Python and of the libraries the analysis depends on are not
recorded in the bundle. A combination on which the tests pass is pinned in
`requirements.lock.txt`.

A change that alters analysis output is treated as a reproducibility break and
is called out in `CHANGELOG.md` under the version that introduced it, whether
or not the way the program is used changed.
