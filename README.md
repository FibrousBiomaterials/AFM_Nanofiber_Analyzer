# AFM Nanofiber Analyzer

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![tests](https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer/actions/workflows/test.yml/badge.svg)](https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer/actions/workflows/test.yml)

![AFM Nanofiber Analyzer overview](assets/afm_symbol.png)

AFM Nanofiber Analyzer is a tkinter-based desktop toolkit for preprocessing
atomic force microscopy (AFM) height images and inspecting nanofiber morphology.
It provides a plugin launcher, a preprocessing pipeline, profile and histogram
tools, and a fiber-tracking viewer for bundle files produced by the pipeline.

It is intended for materials-science and polymer researchers — in particular
those studying cellulose and other nanofibers — who need consistent,
reproducible morphological measurements (length, height, endpoint and kink
counts, and kink angles) from large numbers of AFM scans. General-purpose scanning-probe
software is well suited to image-level visualization and leveling but does not
provide the fiber-centric skeleton tracing, kink detection, and grouped
statistical comparison of nanofiber heights that this workflow targets; AFM Nanofiber Analyzer fills
that gap with a documented, reproducible pipeline and a stable data format.

## Demo

![The four GUI plugins: (a) Image Preprocessor, (b) Plot Profiler, (c) Fiber Morphology Statistics, and (d) Fiber Tracker.](figures/guis.png)

- **(a) Image Preprocessor** runs an AFM height image through background
  calibration, segmentation, and skeletonization, showing the original,
  calibrated, binarized, and skeletonized stages with detected kink points
  overlaid.
- **(b) Plot Profiler** extracts a height profile along a line placed
  interactively on the height map.
- **(c) Fiber Morphology Statistics** shows the distribution of height, contour
  length, straightness, curvature, kink angle, or kink density for one sample
  group or compares it between user-defined groups, per skeleton pixel, per
  unit of contour length, per fiber, per image, or per registered folder, and
  reports per-group statistics.
- **(d) Fiber Tracker** lists the per-fiber quantities the Fiber Morphology
  Statistics can plot — length, median and maximum height, straightness,
  curvature and kink density — plus endpoint and kink counts, and locates each
  fiber in the full scan.

The optional machine-learning tools (GUI05–GUI08) are not shown here; see
GUI Tools below.

## Installation and Usage

Before running the helper scripts, install one of the following Python
distributions:

- Python 3.11 or later from <https://www.python.org/>
- Anaconda or Miniconda from <https://www.anaconda.com/download> or
  <https://docs.conda.io/en/latest/miniconda.html>

### Recommended: use a dedicated venv

Clone the repository, move into the project root, and run the venv launcher for
your operating system. This is the recommended setup because it keeps AFM
Nanofiber Analyzer dependencies separate from packages already installed in
Anaconda or other Python environments.

```powershell
git clone https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer.git
cd AFM_Nanofiber_Analyzer
```

Windows:

```powershell
.\run_venv.bat
```

macOS or Linux:

```bash
chmod +x run_venv.sh
./run_venv.sh
```

`run_venv` is an idempotent launcher that handles both setup and startup. The first run creates the `.venv`,
upgrades `pip`, and installs the project in editable mode (`pip install -e .`),
so all dependencies come from `pyproject.toml` (the single source of truth) and
the `afm-analyzer` / `afm-analyzer-cli` commands are registered. It then starts
`Main.py`, and every later run detects the completed setup and launches straight
from that `.venv` without reinstalling. If `.venv` is later damaged — for
example, files are deleted by accident — the next run repairs it automatically:
a missing interpreter triggers a clean rebuild (the broken `.venv` is removed
first), and a missing setup marker triggers a reinstall. This quick check is
file-existence only, so it does not slow a healthy launch; if a subtler breakage
slips past it, delete the `.venv` folder and run the launcher again to force a
full rebuild. Developers and reviewers can reproduce
the same setup without the launcher using the editable-install commands below;
for an exact, pinned version set, install `requirements.lock.txt` instead (see
Dependencies below).

The launcher also installs the optional file-format converter used by GUI00
(Format Converter) and `cli.py convert` (`pip install -e ".[convert]"`, which
adds the `gwyddionpy-converter` package). Prebuilt converters exist only for
Windows x86_64, Linux x86_64 and macOS; elsewhere that step reports the failure
and setup completes without GUI00. A `.venv` set up before the launcher had
this step runs it once on its next start.

### Anaconda or Miniconda

Starting the application directly from an existing Anaconda `base` environment
is not recommended. Pre-installed binary packages such as NumPy, Matplotlib,
SciPy, and scikit-image may conflict with the versions required by this
application.

If you need to use Anaconda or Miniconda, use the conda launcher. Like
`run_venv`, it is a single, idempotent launcher: the first run creates a
dedicated prefix environment under `.conda-env/` in the project folder and
installs the package into it, and every later run launches the application from
that environment instead of modifying `base`. It self-repairs the same way as
`run_venv`: a missing env interpreter triggers a clean rebuild of `.conda-env`,
and a missing setup marker triggers a reinstall; delete the `.conda-env` folder
and rerun to force a full rebuild. It installs the optional GUI00 converter the
same way as `run_venv`.

Windows:

```powershell
.\run_conda.bat
```

macOS or Linux:

```bash
chmod +x run_conda.sh
./run_conda.sh
```

### Localization

The graphical interface uses Python's `gettext` system for operational UI
strings such as menus, buttons, dialogs, status messages, and tooltips.
Translation catalogs are stored under `locale/`, and the launcher provides the
language selector. The selected catalog directory name is saved in
`.lang_preference`; English is used by default when no saved selection exists.

Scientific and reproducibility-oriented strings, including plot titles, axis
labels, CSV headers, exported result labels, data keys, and units, are kept in
English so analysis outputs remain consistent across languages.

To refresh translation catalogs after editing user-facing strings or plugin
descriptions, run:

```powershell
python prepare_translate_catalogs.py
```

This script extracts gettext messages, adds launcher descriptions from
`PLUGIN_INFO["description"]`, updates the catalogs, removes obsolete
`#~` entries, and compiles the catalogs to `.mo`. It does not fill `msgstr`
values automatically. Commit or back up catalogs first if you need to keep old
obsolete translations for reference.

Do not add `\n` in the middle of a translated sentence only to tune visual line
wrapping. Different languages wrap at different positions, so the UI should
handle wrapping. Use explicit line breaks only when the text needs a meaningful
paragraph or line break in the interface.

After editing `messages.po`, review any `#, fuzzy` entries before distribution.
Fuzzy entries are provisional Babel matches; confirm that the `msgid` and
`msgstr` meanings match and that placeholders such as `{path}`, `%s`, `%d`, and
`\n` are preserved. Remove the `#, fuzzy` line only after the translation is
confirmed. Then compile the catalogs:

```powershell
pybabel compile -d locale
```

The compiled `.mo` files are version-controlled so that fresh clones get
working translations without installing Babel. Commit the regenerated `.mo`
files together with the edited `.po` files; the test suite fails when a
`.mo` file is stale relative to its `.po` source.

When many `msgstr` values are empty, a coding assistant can draft them. Point
it at one catalog and language and constrain it, for example:

> Fill in the <language> translation for every `msgid` whose `msgstr ""` is
> empty in `locale/<Language>/LC_MESSAGES/messages.po`. Do not change `msgid`,
> comment lines, already-filled `msgstr` values, the file structure, header
> fields, or `#~` obsolete entries. An entry whose `msgstr ""` is followed by
> translated continuation lines is not empty—leave it unchanged. For `#, fuzzy`
> entries, check the meaning, placeholders (`{path}`, `%s`, `%d`), and line
> breaks, fix the `msgstr` if needed, then delete the `#, fuzzy` line. Preserve
> placeholders and any required `\n`, and match the information content of the
> `msgid`; do not insert `\n` only to tune visual wrapping. List any entries you
> were unsure about so a maintainer can confirm them in the running GUI.

Always confirm AI-drafted translations in the GUI before distribution, then
compile the catalogs as shown above.

### Manual setup from source

```powershell
git clone https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer.git
cd AFM_Nanofiber_Analyzer

py -3.12 -m venv .venv
.\.venv\Scripts\activate

python -m pip install -U pip
python -m pip install -r requirements.txt

python Main.py
```

### Editable install for development (pip)

The project ships a `pyproject.toml` for development installs. Installing in
editable mode declares all runtime dependencies and registers two console
commands; adding `[dev]` also installs the development tools (pytest,
pytest-xdist, Babel, and ruff):

```powershell
python -m pip install -e ".[dev]"

afm-analyzer                          # launcher GUI (same as python Main.py)
afm-analyzer-cli process data\*.txt   # batch pipeline (same as python cli.py)
```

The editable install targets development from a checkout. End-user
distribution remains the PyInstaller bundle described below.

### Build a standalone Windows bundle

For a reproducible bundle, provision the build environment from the
test-verified lock file so the shipped binary embeds the same dependency
versions the test suite passed against:

```powershell
python -m pip install -r requirements.lock.txt
```

Install PyInstaller before running the build script (it is not part of the
runtime dependencies and is not recorded in the lock file):

```powershell
python -m pip install pyinstaller
```

```powershell
python build.py
```

The build script generates a PyInstaller bundle under `dist/Main/` and copies
the plugin/resource folders needed by the launcher. Distribute the entire
`dist/Main/` folder, not only `Main.exe`.

The bundle does not contain the GUI00 converter: it is a GPL-licensed program
that carries its own set of third-party libraries, so it is installed with pip
instead (see Dependencies). In the bundle, GUI00 reports the converter as
missing unless the `GWYDDIONPY_CONVERT` environment variable names a
`gwyconvert` executable.

## Dependencies

- Python 3.11 or later
- Windows is the primary target platform

Runtime dependencies are declared in `pyproject.toml`, the single source of
truth. The `run_venv` / `run_conda` launchers and the editable install resolve
them automatically, so installing dependencies by hand is not normally
necessary. `requirements.txt` is a generated convenience copy used by the
manual setup path and can be refreshed with `check.py`. PyInstaller is used
only for standalone builds and is installed separately when building a
distribution.

The machine-learning tools (ML Model Trainer and ML Model Compare) need extra,
**optional** packages listed in `requirements-ml.txt`. The classical pipeline
never imports them, so install them only to train or apply an ML model:

```powershell
python -m pip install -r requirements.txt -r requirements-ml.txt
```

These packages (`scikit-learn`, `skl2onnx`, `onnxruntime`, and a `protobuf < 6`
pin) are intentionally kept out of `requirements.txt`, so `check.py` excludes
the ML modules that import them from its base-dependency scan. They are also
available as the `ml` optional-dependency group in `pyproject.toml`
(`pip install .[ml]`).

The optional `convert` dependency (`gwyddionpy-converter`) supplies
`gwyconvert`, the program that runs Gwyddion's file readers for GUI00 and
`cli.py convert`. It is GPL-2.0-or-later, runs as a separate process, and is
never bundled into the standalone build. The launchers install it; otherwise
install it with `python -m pip install -e ".[convert]"` from a source checkout.

For an exact, reproducible environment, `requirements.lock.txt` records a
test-verified snapshot of all package versions:

```powershell
python -m pip install -r requirements.lock.txt
```

The lock file header records the Python version and operating system on which
the snapshot was tested. Use it on a matching environment; on other supported
Python versions or operating systems, install from `pyproject.toml` or the
loose `requirements.txt` so pip can select compatible wheels.

`check.py` also checks dependency consistency and re-pins the lock file; see
the Development Utilities section for its `--verify` and `--pin` modes.

## GUI Tools

### Format Converter — `guis/GUI00_Format_Converter.py`

Convert AFM files in formats this software cannot read into Gwyddion `.gwy`
files, which GUI01 then analyzes. Select a folder: every file directly inside
it whose extension is not one the software already reads (`.txt`, `.csv`,
`.gwy`) or writes (`.b2z`, `.json`, `.npy`) is converted, through Gwyddion's
own file readers, into `<original file name>_converted.gwy` in the same
folder, so `scan.ssp` becomes `scan.ssp_converted.gwy`. The suffix keeps the
converted file apart from a text export of the same scan kept in the same
folder: instruments name those after the raw file (`scan.ssp.txt`), and GUI01
names a bundle after its input less only the last extension, so a plain
`scan.ssp.gwy` would be analyzed into the same `scan.ssp.b2z`. Files whose
`.gwy` already exists are skipped, so a folder can be converted again after new
scans are added. The table shows each file's outcome and the Gwyddion module
that read it.

A converted file is kept only when it contains a channel with a length unit:
Gwyddion also opens ordinary images such as PNG screenshots, which would
otherwise be analyzed as height maps. The converter is the optional `convert`
dependency (see Dependencies); `cli.py convert` runs the same conversion.

### Image Preprocessor — `guis/GUI01_Image_Preprocessor.py`

![Image Preprocessor window: file list with per-file scale, and the original, calibrated, binarized, and skeletonized stages with kink points overlaid.](figures/gui01.png)

Load AFM `.txt` exports or native Gwyddion `.gwy` files, run background
calibration, segmentation, skeletonization, and kink-related feature
extraction, then save a `.b2z` bundle and a parameter JSON file. Each file
carries its own physical scan size (auto-filled from the input, or set per file
by editing the X/Y cells in the file table — including paste from a spreadsheet
— via the batch scale fields, or from a CSV manifest), stored in the bundle for
reproducible length measurements.

Selecting a folder also screens every scan for feedback glitches: a lost
feedback loop displaces whole scan lines, and several analysis steps derive a
threshold from a statistic over the whole image, so one glitch band can
suppress detection across the rest of the field. The stripe-noise-rate column shows
the percentage of scan lines affected, the log lists the glitch-free scan-line
ranges, and those lines are shaded on the Original preview panel. The screening
is a diagnostic only — it changes nothing the pipeline computes.

When a scan is only partly usable, the scan-line-range column analyzes just the
ranges you enter (`473-696,709-842`); "Split by stripe noise" fills it from the
screening and "Undo split" collapses the entries back.
Each range becomes its own entry and its own `.b2z`, and is analyzed as its own
image, which is the point: the stages take thresholds from statistics over the
whole array, so excluding the disturbed lines changes what the rest is compared
against. The recorded scan size is scaled to the range, so a fiber measures the
same whether or not the scan was cropped. The CLI equivalent is
`cli.py process --rows`.

After each file, the log warns when the background calibration may have
lowered fiber heights, and names the setting to analyze again with
(`cli.py process` prints the same warning). Every length the background methods
use is fixed in pixels, so a scan whose fibers span many pixels — a small scan
area at a fine pixel size — can lose fiber height to the background. The
warning compares the analysis with the limits each method was checked to:
for `tophat`, a `tophat_se_size` below 2.5 times the fibers' apparent width; for
`trendfill` and `spline1d`, fiber flanks that step little against the noise, or
an apparent width above 19 px. It also measures, on the fibers the analysis
found, how much of their relief went into the subtracted background compared
with the background just beside them, and warns at a tenth or more; when no
fiber width could be measured, it says that the background could not be
checked, because a calibration that removed the fibers leaves exactly that.
For such scans choose `tophat` with `tophat_se_size` about three times the
apparent width. `tophat` removes less of the height steps between scan lines
than `trendfill`, so horizontal stripes of the raw scan may remain (§1.11 of the
evaluation document). How the limits were set, on zoomed copies of the bundled scans,
is in [Evaluation on particular data](docs/validation.md) §1.8, and how both
kinds of warning fared in §1.10.

The log also warns when the typical fiber height (the median calibrated height
under the skeleton) is less than 20 times the pixel noise of the calibrated
background. A fiber's height is the crest of each cross-section, the largest of
the samples near its top, so noise lifts it, and noise can make the apparent
width of a wide fiber read narrow (Known Limitations below); such a scan should
be measured again with less noise against the fibers. How the limit was set, on
synthetic fibers, is in §4.15–§4.17 of the evaluation document.

### Plot Profiler — `guis/GUI02_PlotProfiler.py`

![Plot Profiler window: a line placed on the AFM height map and the extracted height profile alongside it.](figures/gui02.png)

Load raw, calibrated, or bundled AFM height data and interactively extract
height profiles along selected line segments. The scale defaults to the
recorded (`.b2z`), header (text/CSV), or channel-extent (`.gwy`) scan size so
profile distances are reproducible.

### Fiber Morphology Statistics — `guis/GUI03_Fiber_Morphology_Statistics.py`

![Fiber Morphology Statistics window: two sample groups with their height distributions and a per-group statistics table.](figures/gui03.png)

Compare the distribution of one morphological quantity across user-defined
groups of inputs. The input selector takes either `bundle` — GUI01's `.b2z`
files, which support every aggregation unit — or `fiber csv`, a folder of
`_fibers.csv` files exported from the Fiber Tracker. The CSV path exists
because automatic filters cannot curate a dense network: nearly every traced
fiber there touches a crossing, so the Fiber Tracker's visual exclusion is the
only way to drop debris and scan-line artifacts, and its export is exactly the
population that survived that review. For bundle input, the same exclusions are
applied from each bundle's `_excluded.json` sidecar unless the checkbox is
cleared, and the log reports how many fibers each folder lost. "Apply connection"
does the same for fiber connection: a bundle whose `_connect.json` sidecar was
written by the Fiber Tracker is measured as the whole fibrils shown there
rather than as skeleton fragments, and the log reports how many bundles in
each folder carried those settings. Connection settings are per bundle, so a
folder can be curated one bundle at a time; the count is what makes a
partially curated folder visible.

The quantity selector offers `height`, `contour length`, `straightness`,
`curvature`, `kink angle`, and `kink density` (kinks per micrometer of
contour). All of them come from the same per-fiber measurement `cli.py
measure` and the Fiber Tracker use, because exclusion and connection act on
traced fibers and cannot be expressed on the skeleton mask. Height is the one
quantity that still works on a bundle with no recorded scan size, since
heights do not depend on the pixel size; the rest need the scan size to turn
track steps into nanometers.

Two settings keep bundles of different scans and analyses comparable.
"Common length floor" (on by default) leaves out of every quantity the fibers
shorter than the longest of the compared bundles' length floors. Binarization
removes components shorter than `h_length` pixels in every direction and those
of `area_min` pixels or fewer, so the shortest fiber that remains grows with the
pixel size, and a coarse scan contains none of the short fibers a fine scan
keeps (`measure.length_floor_nm`; see
[Evaluation on particular data](docs/validation.md) §2.8). The floor and how
many fibers it removed are logged; fiber CSV input records no pixel size and is
not cut. "Kink threshold" applies to `kink angle` and `kink density`. Left
blank, each bundle's kinks are counted at the threshold it was analyzed with,
and the log warns when the compared bundles differ. A value selects every
bundle's kinks again at that interior-angle threshold and gives the kinks,
angles and unjudged bends an analysis at it reports, because a bundle of format
1.6 or later stores the bends below its threshold (see `docs/algorithms.md`, §4.5).

Every quantity here describes the shape of an individual fiber. Coverage-type
quantities are deliberately absent: the specimen is a dispersion drop-cast onto
the substrate and dried, so how densely it covers the scan is set by the
dilution, the drop volume, and where in the dried droplet the scan was taken,
not by the material.

Every fiber is measured along its **centerline**: the skeleton decides which
pixels form one fiber, and each skeleton point is then moved to the midpoint of
the fiber's height cross-section at half its maximum (see
`docs/algorithms.md`, §4.2). Contour length is the Euclidean length of that
line, and the heights are read along it. A bundle analyzed before format 1.1 is
measured along its skeleton track until it is re-analyzed, and the log says so.

The centerline is an analysis parameter, `centerline_method` (GUI01's
Kinkdetector group, or `cli.py process --centerline`). The default, `half_max_025w`,
is the line described above. Seven alternatives compared while choosing it can
be selected to check that choice on your own images: the half-maximum line
smoothed over half a width (`half_max_05w`), the skeleton pixels themselves
(`skeleton_pixels`), the skeleton smoothed over 0.5 or 1 apparent width
(`smoothed_skeleton_05w`, `smoothed_skeleton_1w`), the quarter-maximum midpoint
(`quarter_max`), the height-weighted centroid (`centroid`), and the section
crest (`crest`). Kinks are judged on the chosen line and every measurement reads
it, so results from different lines are not comparable; the bundle records the
line, GUI04 names a non-default one when it opens the bundle, and GUI03 names
the lines of each folder whenever one is not the default and runs no
between-group test across bundles on different lines. How each line is
placed is in `docs/algorithms.md` §4.2 and `docs/gui04_measurements.md` §2.8,
and what it did worse than the default in the comparison is in
`docs/validation.md` §4.3.

`straightness` divides the Euclidean distance between a fiber's two ends by its
contour length. A straight fiber reads 1.0 up to the small lateral noise of the
line (0.9994 on a synthetic straight fiber). On a bundle older than format 1.1
it divides the length of a digitised straight line between the endpoints by the
contour length, both measured with the same corrected chain-code metric, which
puts a straight skeleton track at exactly 1.0.

`curvature` is the mean turning rate along a fiber, measured over an arc window
set by the "Curvature window" entry. The window is not optional: over a few pixels the
turning angle is set by the line's own lateral noise rather than by the fiber's
shape. Against synthetic arcs of 80–400 nm radius (2 nm pixels), the
centerline's estimate was within 2% of 1/R with a 100 nm window and within 3%
at 50 nm, while a 20 nm window read the 400 nm arc as 1.9 times too curved; on
the skeleton track, whose steps are orthogonal or diagonal only, a 20 nm window
was off by 1.3–5.3 times.
<!-- TODO(review): the 20 nm-window figures (1.9 times; 1.3-5.3 times) were not
reproduced when the curvature window was made symmetric; the 100 nm and 50 nm
figures were measured again on synthetic arcs of 80-400 nm radius and still
hold. --> Raising the window smooths the estimate but drops
every fiber shorter than it, so the log reports how many fibers that excluded.

`contour length` has one more setting, "Fibers at frame". A
fiber that reaches the edge of the scan continues outside it, so its measured
length is only a lower bound, while its height, curvature and kinks remain valid
for the part inside; the setting therefore applies to length only. `include`
(the default) aggregates every fiber, and the figure, the log and the statistics
CSV report what share of each group's fibers reach the frame; `exclude` leaves
out the fibers whose skeleton reaches the outermost row or column. Excluding them
alone biases the distribution toward short fibers, because a long fiber is more
likely to reach the frame. Under either setting the shift depends on how long the
fibers are against the scan, so the log warns when the bundles compared under
`include` or `exclude` differ in scan size by more than 1 %. `Miles-Lantuejoul`
reduces the bias: it also weights each remaining fiber by the
inverse of its chance of fitting inside the frame —
(W − 2)(H − 2) / ((W − 1 − w)(H − 1 − h)) for a W × H pixel image and a w × h
skeleton bounding box. The weights have no upper bound — a fiber whose box
nearly fills the frame weighs many fibers — so the log and the figure report the
effective sample size (Σw)²/Σw² and the log the share of the total weight the
heaviest fiber carries. Weighted fiber samples are not tested between groups,
because Mann-Whitney U and KS take no weights; at the `image` and `folder` units
each sample is the weighted median of one scan or folder, an unweighted value,
so those units are tested with the correction in place. The weights restore only
lengths that were seen: a length approaching the scan size fits inside the frame
at few orientations or none, so the distribution still reads short there. The
correction covers the frame only: a
fragment cut at a crossing is still counted as a whole fiber, and the log
reports how many of the remaining lengths are such lower bounds. A fiber CSV
exported before the frame columns existed records no frame test, so it is left
out of the length aggregation under `exclude` and `Miles-Lantuejoul`, and the
log names it.

`Kaplan-Meier` also takes in the fibers cut at a crossing. It estimates the
distribution of fiber lengths from every fiber with an end of its own
(`lib.measure.kaplan_meier_length_weights`): a fiber whose two ends are both its
own — neither cut at a crossing nor on the frame — is a length seen whole, one
with a single end of its own is known only to be at least as long as measured
and enters as a censored observation, and one with neither is not used. The
figure shows the fibers seen whole, weighted by the estimate, and the log says
how many fibers of each kind there were and what share of the distribution lies
beyond the longest fiber seen whole, where it cannot be estimated. On straight
segments scattered at random and cut at crossings and at the scan border, the
estimate recovered the quartiles and the 90th percentile of the true length
distribution within 2 %, while the fibers seen whole alone read up to 30 % short
([Evaluation on particular data](docs/validation.md) §6.3). The estimate assumes
that where a fiber is cut does not depend on its length; in that simulation the
segments were spread evenly over a region larger than the scan and the
crossings fell along each segment at random. It is computed per registered
folder and offered for the `fiber` unit only, because the median of one scan or
folder can itself lie beyond what was seen whole. The part of the distribution
beyond the longest fiber seen whole is never filled in. Each folder's unplaced
share lies somewhere beyond the longest fiber that folder saw whole, so a
median or quartile that depends on where it lies is shown as the range it can
take, "[lower, upper]", or "> lower" when it has no upper end: the lower end
places each folder's share just beyond that folder's own longest fiber seen
whole, and the upper end places it at infinity. With one folder this is
"> the longest fiber seen whole". The log and the statistics CSV also give a
95 % interval for each quartile from resampling the fibers within each folder,
which covers the sampling of the fibers as well. The mean, standard deviation
and mode are left blank because they depend on the unplaced part, the
histogram bars and the ECDF fall short of one by its share, and the figure
states the share. A
fiber CSV that does not record which ends lie on the frame is left out, and the
log names it.

A separate aggregation-unit selector decides what counts as one sample:
`pixel` (one skeleton pixel), `length` (one skeleton pixel weighted by the
contour length it represents), `kink` (one kink), `fiber` (one fiber, using
the median within that fiber for height), `image` (one scan), or `folder` (one
registered folder, all of its scans together). An `image` or `folder` sample
pools the fibers it holds: the median of their values, the median of all its
kink angles for `kink angle`, and its total kink count divided by the total
judged length for `kink density`. A `folder` value therefore weighs each scan by
how many fibers it holds, so a scan with many fibers outweighs a sparse one. Kink angle has no `fiber` unit, because the
kinks along a fiber are distinct defect events rather than repeated
measurements of one fiber property, so a per-fiber median of their angles
describes nothing about the fiber. Kink density is pooled rather than taken as
a median of per-fiber densities, because when more than half of an image's
fibers carry no kink that median is 0 whatever the others do. At the `fiber`
unit each fiber's kink density is weighted by its judged length: a fragment
judged over a few nanometres reads a very large density from a single kink, and
counted as one sample it would pull the distribution as far as a long fiber
does. The weighted mean is then the same pooled ratio, and the weighted samples
are not tested; test at `image` or `folder`. This distinction
is reported, not just applied: pooled skeleton pixels are not independent
observations — a long fiber contributes more pixels than a short one — so
the statistics table and the figure annotation give the sample count broken
down into samples, fibers, and images.

`length` exists because counting points equally carries two biases. There is
one point per skeleton pixel, and the skeleton alternates orthogonal and
diagonal steps, so within one image the stretch of line a point stands for
varies by a factor of about 1.41; across images
the pixel size follows the scan size, so a finely sampled scan contributes more
points per micrometer of fiber and dominates a pooled distribution. Weighting
each point by its step length removes both and makes the distribution
scale-invariant: it describes the fraction of observed contour length at each
height rather than the fraction of sampled points. Its sample size is reported
as a contour length in micrometers, and its raw-value CSV carries a
`weight_nm` column so the exported file reproduces the same distribution.

The plot selector offers `histogram`, `ECDF`, and `box`. The ECDF places every
group on one axes without a bin width to choose, so a difference cannot be made
to appear or disappear by rebinning; the box summarises each group from the same
quartiles the table reports, weighted ones included, which Matplotlib's own
boxplot cannot compute.

Below the statistics table, a comparison table tests every pair of groups with
a two-sided Mann-Whitney U test, Holm-corrected across all pairs, and reports
Cliff's delta as an effect size that does not grow with sample size. Mann-Whitney
U is the primary test. A two-sample Kolmogorov-Smirnov p-value is shown beside it
uncorrected, as a reference for differences in the shape of the distribution,
because reading whichever of the two came out smaller would test each pair
twice; the comparison CSV also holds its Holm-corrected value. The correction
covers one quantity at a time, so testing several quantities is a further
multiple comparison, left to the reader, and a note under the table says so.
Under `include` and `exclude` the same note says that a length comparison also
holds a difference in frame bias: the frame shortens long fibers more, even at
one scan size. The tests are offered only for the `fiber`,
`image`, and `folder` units: skeleton pixels, length-weighted points, and
several kinks from one fiber are not independent observations, so a p-value
over them would measure how finely the images were sampled rather than whether
the specimens differ. The three testable units differ in what they count as
independent. Fibers of one image, and scans of one folder, share a
preparation, so at `fiber` and `image` a p-value shrinks with the number of
fibers or scans rather than the number of specimens, and a note under the table
says so. When each folder holds one specimen, `folder` is the unit that tests a
difference between specimens; a group then needs at least three folders to be
tested. Three is the fewest at which a p-value is computed, not the fewest at
which one can be significant: two groups of three folders that do not overlap
at all and hold no equal values give p = 0.10, and two groups of four give
p = 0.029. A note under the
table names every pair too small to reach p < 0.05. For `kink angle` and
`kink density`, kinks judged at different thresholds are different definitions
of a kink, so such bundles are not tested; entering a kink threshold applies one
to every bundle. The table shows each group's median
apparent width W (the scale its kinks were judged at, also in the statistics
CSV), the log gives each group's median pixel noise, and it warns when the
bundles differ in pixel size or format or when a bundle's fibers stand below the
noise limit of the analysis warning. When a pair's values can
be split between the two groups in at most 100,000 ways, both p-values are
computed by counting every split, which stays exact when values are tied, so
two groups of three still cannot get below p = 0.10. A larger pair with equal
values and at most 5,000 values is tested on 20,000 random splits with a fixed
seed, so its p-value cannot read below 1 in 20,001. Any other pair uses scipy's
Mann-Whitney U with a tie correction and its two-sample KS test, whose p-value is
conservative when values are equal.

Each group reports median and interquartile range alongside mean, standard
deviation, and mode, because fiber morphology distributions are right-skewed
and the mode moves with the histogram bin width. The standard deviation of an
unweighted sample is the sample standard deviation (divided by n − 1, blank for
a single sample); a weighted one (`length`, `Miles-Lantuejoul` or
`Kaplan-Meier` per fiber, or `kink density` per fiber) is divided by the total weight. The table heading and the `std definition`
column of the statistics CSV say which. Samples outside the plotted
range are reported in the log as a percentage rather than dropped silently;
the summary statistics always describe the whole sample. A group with fewer
than eight samples is flagged as one whose histogram shape cannot be read —
the normal situation for `image` and `folder`, where a group holds as many
samples as it holds scans or folders, and where the table's median and IQR are
the output to read.

### Fiber Tracker — `guis/GUI04_Tracking_fiber.py`

![Fiber Tracker window: per-fiber statistics table beside the full AFM overview with the selected fiber highlighted.](figures/gui04.png)

Load `.b2z` bundles, rebuild tracked `Fiber` objects, inspect individual
fibers, export plots, and export fiber statistics to CSV.

The fiber table lists length, median, maximum and 90th-percentile height,
`straightness`, `curvature`, endpoint and kink counts, `kink density`, the
number of bends measured but not judged (`unjudged`), the apparent width `W`
the kink rule was scaled by, and the fraction of the fiber's line that was
actually located on the fiber (`reliable`), for each fiber. Those values are
the same ones GUI03 histograms, computed by the same `lib.measure` functions
and shown here beside the fiber they describe, because a pooled distribution
gives no way to tell whether an individual value is right. Select a row and
the overview highlights that fiber, so a number can be read against the shape
it came from. The table scrolls horizontally, which keeps every column
reachable without squeezing the overview. A `≥` in front of a length marks a
lower bound: the fiber reaches the frame, or has an end cut at a crossing or by
the height filter, so it continues past what was measured.

Heights are the crest of each height cross-section, not the image read at the
line, and the median, maximum and 90th percentile leave out the last width of
an end that is a cut at a crossing rather than a fiber end, and any bridge the
fiber connector interpolated; the height profile draws those samples dashed.
`kink density` divides by the judged length — the contour less 1.5 widths at
each end, where the kink rule judges nothing — so a fiber too short to judge
shows a blank cell rather than 0. A blank `W` cell means the fiber's sections
gave no usable width and the fixed fallback was used; the log says how many.

`kink angle` is the one plotted quantity with no column. A cell holds one
number, but the kinks along a fiber are distinct defect events rather than
repeated measurements of a single fiber property the way height pixels are, so
a per-fiber summary of them describes no property of the fiber — and for most
fibers it would degenerate, since a fiber usually carries zero or one kink. The
individual angles are exported in full by the CSV, in the `kink_angles_deg`
column.

A curvature cell can be blank: a fiber shorter than the curvature window has no
curvature, and showing 0 would read as perfectly straight. A kink density of 0
is not blank, because zero kinks over a judged contour length is a real
measurement. The log reports how many fibers the curvature window excluded.
That window is the `lib.measure` default, which is also GUI03's default.

Kinks are drawn as filled cyan points on the fiber's line, in the fiber view
and in the overview. A bend closer than 1.5 apparent widths to an end of a
fiber is drawn as a grey hollow circle instead: the kink rule measures it but
does not judge it, because too little fiber lies on one side, and it is not
counted in any kink number (see `docs/algorithms.md`, §4.4). The reference
kink detection was developed against was marked by an AI coding agent
(`docs/validation.md`, §4.4). Against the kinks two of the authors marked on the
same scans, independently and without having seen the detector's output, it
found 64 of the 76 both marked as clear (`docs/validation.md`, §4.19). Check
kink counts against the drawn points before relying on them.

Skeleton fragments split at crossings and branches can be reconnected into
whole fibrils before measurement. "Auto Connect" searches for continuations and
adopts what it finds; "Connect Manually" offers, for one selected fiber, the
candidates near its ends — with the distance, the angle, and whether the
automatic search's gates accept each one — so a continuation the automatic
gates declined can still be joined by eye; each partner fiber is listed once.
"Disconnect" lists every junction in the image and cuts the chosen ones, or
all of them. "Undo" walks back one connection operation (an automatic run,
a manual join, or a disconnection), so undoing a disconnection joins the
fibril again. These are buttons rather than a mode switch because what they
produce is a result that is kept: pressing "Auto Connect" again discards the
current connection (it asks first), and editing a threshold changes nothing
until the next press. Connection and the height filter compose in "connect,
then filter" order: with both in effect the height filter slices each
connected fibril by its own height profile (including bridge heights), so the
two are not mutually exclusive.

"Save Curation" writes the exclusion set and the connection result together,
to `<stem>_excluded.json` and `<stem>_connect.json` beside the bundle, so the
Fiber Morphology Statistics can aggregate the same population this window is
showing. One press writes both and there is no way to write only one: while
they had separate buttons, saving the connection, turning it off, curating as
fragments and saving the exclusions left the pair on disk describing a state
that was never on screen, and GUI03 then aggregated 29 whole fibrils where the
window showed 56 fragments with nothing to say so. What is stored is which
fragments are joined, in what order and orientation — not the settings that
produced them, and not whether a join was automatic or manual. Storing the
result is what stops an exclusion from *creating* a connection: with `A-B-C`
recorded and `B` excluded, `A` and `C` stay separate, where re-running the
search would have joined them because `C` had become `A`'s only remaining
candidate. Fragments are named by an anchor pixel on their track and the file
carries a fingerprint of the skeleton it was built on, so re-analyzing the
bundle in the Image Preprocessor makes the measurement refuse the file rather
than silently measure against a skeleton that no longer exists. Loading a
bundle that carries such a file restores its connection, and the save button is
enabled exactly when the file no longer matches what the window shows. Unlike
the exclusion sidecar, saving with nothing connected records an empty result
rather than deleting the file, which keeps the thresholds that were tuned.

Fibers can also be excluded by hand: select one, check it in the overview, and
"Exclude selected" drops it from the table, the overview, and the CSV export.
"Undo last" undoes the last exclusion, and pressing it repeatedly walks back
through them in reverse order. Changes take effect in the views at once but
reach the sidecars only when "Save Curation" is pressed, because those files are an
analysis input — GUI03 aggregates over what it says — and a mis-click should
not rewrite it on its own. Leaving a dataset with unsaved changes (selecting
another dataset, changing folders, or closing the window) offers to save,
discard, or cancel, so the choice is never made silently. This is
what makes a dense network analyzable at all — nearly every fiber there touches
a crossing, so no automatic filter can separate debris and scan-line artifacts
from real fibrils. Exclusions are written to `<stem>_excluded.json` beside the
bundle, so they survive the session, travel with the data, and can be audited or
edited outside the app. Each exclusion records an anchor pixel on the excluded
fiber's track rather than its row number, because turning fiber connection on or
off renumbers the list while the pixel keeps its meaning. "Exclusion settings" opens a
window listing them, where any one or all of them can be restored.

"Exclude non-isolated" is the bulk counterpart of "Exclude selected": it excludes, in one
press, every fiber whose whole length could not be measured
(`lib.measure.isolated_fiber_flags`) — one that touches another fiber somewhere
along its path, one that runs off the edge of the scan, or one the connector
can see a continuation past. A fiber cut where it crosses another one has a
truncated length rather than a short one, so leaving those fragments in the
population biases length statistics low. The fibers that remain are not an
unbiased sample of fiber lengths either: among straight segments placed at
random, the median length of the isolated ones was 9 % to 23 % below that of
all of them, the more so the denser the scene
([Evaluation on particular data](docs/validation.md) §6.2). The `Kaplan-Meier`
length estimate of Fiber Morphology Statistics uses the cut fibers as well. The excluded fibers are recorded like
any hand-picked exclusion, with the note `not isolated`, so one press of
"Undo last" takes them all back and "Exclusion settings" shows why each one went.

Because this is an exclusion rather than a view filter, the verdict is taken
once, on the fibers as they were traced, and the height filter can then be
applied to the isolated population. Nothing may be connected: isolation is
defined on the fragments as traced, and connection joins a fiber across a
crossing into the network so that it stops being isolated. The two are
alternative answers to fragmentation — measure only what is whole, or make it
whole — so the button reports the precondition instead of taking the
connection apart on its own. In a dense network
most fibers reach a crossing, so a small remainder is the expected outcome
rather than a detection failure. Note that the test is about fiber topology,
not about whether an object is a fiber: a scan-line artifact touches nothing
and survives it, which is what GUI01's stripe-noise screening is for.

The AFM overview carries the same pan/zoom toolbar as the Plot Profiler, plus
a reset button, a "zoom to selection" button, and a toggle for the fiber
numbers and boxes. Zoom is what makes a dense scan legible: at full view the
per-fiber numbers overlap into noise, and they are also the largest single cost
in a redraw, so switching them off or zooming in (which draws only the numbers
inside the visible region) makes panning noticeably more responsive. Changing
vmin/vmax, a filter, or the display mode keeps the current view; switching the
tick unit or the scan size rescales the axes and resets it. Selecting a fiber
that lies outside a zoomed-in view pans to it without changing the zoom level.
Saving the overview image exports exactly the region on screen.

In the individual-fiber window, the enlarged image keeps an adjustable margin
around the tracked range (default 10 px; 0 restores the tight crop) and marks
that range with a dashed box. The tracked bounding box fits the fiber exactly,
so without a margin both ends of the fiber sit on the frame and the image
cannot show whether tracking stopped at a real end point or where the fiber
crosses a neighbor — the very distinction the two filters above are about. The
margin re-crops the same calibrated image for display only; no measured value
depends on it.

### Machine-learning tools (optional, experimental)

The ML Model Trainer and ML Model Compare are an **optional, experimental**
addition. The classical preprocessing pipeline (GUI01–GUI04 and `cli.py`) runs
without any machine-learning dependency; the ML tools inspect binarization as a
learnable pixel-classification step -- and background correction as either
a mask-classification or a surface-regression step -- and stay fully opt-in.

#### ML Model Trainer — `guis/GUI05_ML_Model_Trainer.py`

Build a per-pixel training dataset from `.b2z` bundles, cross-validate a
decision-tree model, and export it as a model file whose extension encodes the
task (`.afmb` / `.afmm` / `.afms`). Three tasks are selectable: binarization,
background fiber-candidate mask, and background-surface regression. The two
background tasks are the alternative background-correction approaches, kept
side by side so they can be compared; both read the raw height image, so their
bundles need the optional `original` key (written with `save_original`) or the
raw input file beside the bundle. Part of the optional, experimental
machine-learning workflow; the ML dependencies (see Dependencies) are loaded
only when a training run starts.

#### ML Model Compare — `guis/GUI06_ML_Model_Compare.py`

Apply a trained model to `.b2z` bundles and compare it against the classical
result in a 2x3 panel grid: the input and the difference on the left, each
side's raw stage output in the middle, and each side's integrated result on the
right. Binarization and background-mask models are scored mask-to-mask with
Dice at both stages; a background-surface model is scored in nanometers against
the surface the pipeline subtracted, with both corrected images shown side by
side. Use it to judge whether a model is worth integrating before adding it to
the preprocessing pipeline.

#### ML Connect Annotator — `guis/GUI07_ML_Connect_Annotator.py`

Review fiber-connection candidates in a `.b2z` bundle and record which fragment
ends belong to the same fibril. Click a candidate to cycle its verdict, add a
connection the proposals missed, and save the judgements to a
`<stem>_connect_labels.json` sidecar beside the bundle; the bundle itself is
never modified. Unlike the pixel models, these labels cannot be distilled from
the pipeline -- no rule in it knows which fragments form one fibril -- so this
human review is what trains the connection model.

#### ML Mask Annotator — `guis/GUI08_ML_Mask_Annotator.py`

Correct the pipeline mask the ML Model Trainer would otherwise train on, for
the binarization or background fiber-candidate task. Brush pixels to fiber or
to background, on the mask alone or over the height image, compare the result
against the pipeline's own mask in the three previews, and save to a
`<stem>_mask_labels.b2z` sidecar beside the bundle; the bundle itself is never
modified. Only the pixels that end up differing from the pipeline's mask are
stored, so a corrected pixel stays distinguishable from one the pipeline
happened to get right. A model distilled from the pipeline alone can imitate it
but not beat it; selecting `expert_corrected` as the trainer's label source is
what lifts that ceiling.

## Supported Input Formats

`lib/afm_io.py` loads text/CSV height exports and auto-detects the header
length, column count, delimiter, and encoding (UTF-8, cp932/Shift-JIS, latin-1
fallback), so no import settings are required. Two layouts are recognized
(the multi-column delimiter, comma or whitespace/tab, is auto-detected):

| Layout | Typical source | Description |
|---|---|---|
| Multi-column | Shimadzu SPM-9600 | Comma-separated values, one row per scan line. Non-square scans are supported. |
| Multi-column | Gwyddion "Export Text" | Whitespace/tab-separated matrix with a localized `# Width` / `# Height` / `# Value units` comment header. See below. |
| Single-column | Bruker NanoScope | Text header lines (e.g. `Height(nm)`) followed by one value per line. The value count must be a perfect square; the data is reshaped to `(s, s)`. |

Height arrays are returned in nanometers. Files without a recognized value-unit
header are assumed to already contain nm values; Gwyddion Export Text files
that declare a supported length unit are converted to nm. The physical scan
size is read from the input when present (Shimadzu `SizeX` / `SizeY`,
Gwyddion `# Width` / `# Height`, or native `.gwy` channel extents) and stored
in the bundle as the spatial calibration. Inputs without a recorded scan size
(e.g. bare Bruker NanoScope exports) take it from the GUI/CLI instead.

Representative inputs are bundled under `testdata_tunicateCNF/` and
`testdata_higherplantTOC/` (multi-column scans), `testdata_Bruker_txt/`
(single-column Bruker export), `testdata_Gwyddion_txt/` (Gwyddion Export
Text), and `testdata_Gwyddion_gwy/` (native `.gwy`).

These example AFM datasets were acquired experimentally by the project authors
and are included as reproducible example inputs. The authors confirm that they
have permission to redistribute these datasets.

### Other instruments via Gwyddion

Files from instruments without a layout above (Asylum Research, JPK, Park
Systems, Nanonis, Olympus, …) are supported through
[Gwyddion](http://gwyddion.net/), the free SPM toolkit that reads 100+ native
formats. There are three routes:

**Native `.gwy` files (recommended).** Gwyddion's own `.gwy` files are read
directly, with no manual export step: select a `.gwy` in GUI01 (batch folder),
GUI02 (Plot Profiler), or `cli.py process`, exactly like a text scan. A `.gwy`
container holds several channels (topography, phase, amplitude, …); the
topography/height channel is auto-selected, and you can override it by id or
title — a dropdown appears in GUI02 for multi-channel files, and `cli.py
process` accepts `--channel <id|name>`. Length-valued channels are converted
from their SI unit to nm and the scan size is read from the channel extents.
An explicitly selected non-length channel is passed through in its native
values; it is not suitable for workflows or labels that assume height in nm.
Reading `.gwy` requires the lightweight, pure-Python `gwyfile` package (a
declared dependency); it is imported lazily, so text-only workflows never
load it.

**Batch conversion to `.gwy` (GUI00 or `cli.py convert`).** Vendor files can be
converted into `.gwy` files without opening Gwyddion: GUI00 (Format Converter)
and `cli.py convert` run Gwyddion's file readers through the `gwyconvert`
program of the optional `convert` dependency, whose package contains the
Gwyddion libraries it needs. The resulting `.gwy` files are then read as
above.

```powershell
python cli.py convert raw_scans\
```

`convert` takes folders or files, converts every file except `.txt`, `.csv`,
`.gwy`, `.b2z`, `.json` and `.npy` into `<original file name>_converted.gwy`
beside it,
skips inputs whose `.gwy` already exists, and exits with a non-zero code when
any file could not be converted.

**Export Text (`.txt`).** Alternatively, in Gwyddion open the file, then
**File > Save As** and choose **"Export Text"** (a plain-text data matrix),
which this loader reads as `.txt`. Gwyddion writes the matrix in SI units
(meters) with a small comment header recording the scan size and value unit;
both are normalized automatically (heights to nm, sizes to µm). The header keys
are written in Gwyddion's UI language — English (`# Width`/`# Height`/`# Value
units`) and their Japanese-localized equivalents are both recognized, because
keys are parsed from the value structure rather than the translated words. Keep the
informational header enabled on export so the scan size is preserved; otherwise
set it in the GUI/CLI. Bruker `.spm` binaries can likewise be exported to text
from NanoScope and read via the single-column layout above.

The background calibrator (`BGCalibrator` in `lib/bg_calibrator.py`)
implements general line-scan AFM background correction and is applied to both
formats. It was developed on Shimadzu SPM-9600 scans and was historically
named `BG_Calibrator_shimadzu`; that import path and class name remain
available through a compatibility shim.

## Analysis Pipeline

![Shared preprocessing and analysis workflow: AFM height input, the GUI01 preprocessing stages, the `.b2z` bundle, and the downstream GUI analyses.](figures/pipeline.png)

Text and CSV exports are read by `afm_io.load_afm_text()`, native Gwyddion files
by `gwy_io.load_gwy_image()`. Both feed `lib.pipeline.process_file` — the code
path shared by GUI01 and `cli.py` — which applies `BGCalibrator`, `Segmenter`,
`Skeletonizer`, and `KinkDetector` in that order and writes one
`<input_stem>.b2z` compressed TreeStore bundle and one
`<input_stem>_param.json` per input. The Plot Profiler (GUI02), Fiber Morphology
Statistics (GUI03), and Fiber Tracker (GUI04) then read those bundles.

The preprocessing parameters are stored in the generated
`<input_stem>_param.json` file. They cover background calibration, segmentation,
skeletonization, and kink detection settings, including options such as
background method, threshold values, branch pruning length, and kink angle
threshold.

### Command-line batch processing

The same pipeline can be run without the GUI through `cli.py`, which calls
`lib.pipeline.process_file` — the identical code path used by GUI01 — so CLI
and GUI analysis arrays and parameters match for the same input and settings.
Run-specific provenance such as `created_utc` naturally differs. This supports
scripted batch runs and reproducible analyses.

```powershell
# Print the default analysis parameters as an editable JSON template.
python cli.py show-params > my_param.json

# Process files with default or customized parameters.
python cli.py process testdata_tunicateCNF\*.txt
python cli.py process scan.txt --params my_param.json --output-dir results --overwrite
```

`process` writes one `.b2z` bundle and one `_param.json` per input, next to
the input file unless `--output-dir` is given. Inputs whose outputs already
exist are skipped unless `--overwrite` is passed. `--save-original` embeds the
raw height image in the bundle under the `original` key. With `--strict`,
unknown keys in the `--params` file are an error instead of being ignored,
which catches typos that would otherwise silently fall back to defaults.
`--format` forces the input text layout (`multi-column` or `single-column`)
when auto-detection would lock onto a numeric header block; the resolved
layout is always recorded in the bundle metadata (`input_format`) for audit.
`--scale-um` records the physical scan size (X / width, in micrometers) in the
bundle, overriding the value read from the instrument header; when omitted, the
header scan size is used if present, otherwise no scan size is stored. It is
applied to both axes unless `--scale-y-um` records a different Y (height) size
for a rectangular scan. Because the scan size travels per file, a folder mixing
scans of different sizes is processed correctly without one batch-wide value.

### Validating bundles

The `.b2z` contract (required keys, array shapes, mask values, kink-angle
units, format version) is defined in code by `lib/bundle_schema.py`. The
pipeline validates every bundle before saving and the measurement layer
validates at load time; `validate` runs the same checks on demand:

```powershell
python cli.py validate results\*.b2z
```

Each bundle is reported as `OK` (with format version, image size, kink count,
and provenance status) or `INVALID` with the specific contract violations.
The exit code is non-zero when any bundle fails, so the command can guard
scripted workflows.

### Judging the background estimate

Which of the three `bg_method` strategies suits a sample is not obvious in
advance, so `lib/bg_quality.py` scores the result. The metrics exist to screen
which scans are worth training an ML model on: the classical pipeline's output
is what the ML tasks are trained against, so a scan whose background correction
went wrong supplies bad labels. `bgquality` reports them for bundles you
already have:

```powershell
python cli.py bgquality results\*.b2z --csv comparison.csv
```

Each bundle prints three lines, which are the seven metrics in condensed form:

```text
[1/5] CNF0425_US0_20250428-162857_T.ssp .b2z (trendfill)
    halo = -0.037 nm (asym -0.075, at 12.000 px, wide +0.005)
    stripes = 0.002 / 0.004 nm (row/col)
    mask footprint = +0.124 nm
```

| Printed as | Metric |
|---|---|
| `halo` | `halo_nm` |
| `asym` | `halo_asymmetry_nm` |
| `at ... px` | `halo_position_px` |
| `wide` | `halo_wide_nm` |
| `stripes` | `row_residual_nm` / `col_residual_nm` |
| `mask footprint` | `mask_footprint_nm` |

`at n/a px` means no significant extremum was found, which is also why `halo`
reads exactly `+0.000`: the search ran and there was no halo. The
`mask footprint` line is omitted for `tophat`, which builds no fiber mask.
`--csv` writes the same seven metrics unrounded, one row per bundle, under
their full names.

Plain `bgquality` scores each bundle against its own fiber mask, which is right
for looking at one run. Use `--union-mask`, or `bgcompare` below, when the
inputs are different settings applied to the same scan — otherwise the stripe
residuals are computed over different substrate masks and are not comparable.

The metrics are computed from the bundle every time and are deliberately not
stored in it. They are exactly reproducible from the arrays and parameters the
bundle already holds, so a stored copy would only save about a second per file
while making it possible to read back values from an older definition of the
metrics and compare them, unmarked, against current ones.

Three defects are measured. Each was observed to occur while the other two read
clean, and each points at a different fix.

**A halo beside fibers**, from a background estimate that is wrong close to
them. Read `halo_nm` against `global_threshold` (0.3 nm by default): a residual
above that binarizes as a phantom fiber running parallel to a real one.

| Metric | Meaning |
|---|---|
| `halo_nm` | Height left behind (positive) or over-subtracted (negative). Exactly `0.0` when the search found nothing. |
| `halo_asymmetry_nm` | A trough on one flank and a ridge on the other. This antisymmetric artifact averages to zero in any statistic that pools both flanks, so it needs its own number. |
| `halo_position_px` | How far from the fiber the defect peaks. A halo hugging the fiber points at the mask boundary, one further out at the smoothing window. |
| `halo_wide_nm` | A halo broader than the cross-section, which drags the cross-section's own reference level with it and would otherwise read as no halo at all. |

**Stripe residual**, from line-to-line offsets the background model did not
remove. `row_residual_nm` and `col_residual_nm` are the strength of horizontal
and vertical stripes; read them against `global_threshold` too, and read them
as a pair — a large ratio between them identifies the stripe direction and so
which `spline1d_axis` would fix it.

**A mask footprint**, from over-dilating the calibrator's fiber mask until it
excludes real substrate structure from the background pool. The model then
cannot reproduce that structure, and the fiber floats above the background.
`mask_footprint_nm` is the step this leaves at the dilation radius; it is unset
for `tophat`, which builds no fiber mask.

Halo detection samples a cross-section perpendicular to the local fiber
direction at points along the skeleton and never consults the binarized mask,
because a halo running parallel to a fiber merges into that fiber's binarized
component and becomes invisible to any mask-anchored measurement.

The halo is measured at the extremum located from the cross-section's
derivative — the fiber apex, then the turning point where the surface stops
descending — rather than by averaging a band placed by a rule of thumb, which
only partly overlaps the real feature and understates exactly the large halos
that matter most. Its distance from the fiber is reported alongside its height.

One limitation is worth knowing: a *positive* halo close enough to the fiber
only makes the flank decay more slowly, leaving the profile monotone with no
feature separating halo from fiber tail. `halo_nm` reads exactly `0.0` there,
which is the honest answer — but `mask_footprint_nm` and `halo_wide_nm` cover
the systematic versions of that case, so check those too. A trench at the same
distance always turns the profile around and is found.

How far each cross-section reaches is not a fixed number of pixels: the fiber
width is measured from the cross-section itself (at half maximum, so a halo
cannot influence it), and the sampled length grows with that width and with
the mask dilation radius. When the image is too small to reach that far, the
result says so in `warnings` rather than reporting features it never sampled.

There is deliberately no single composite score: combining these into one
number requires weights with no physical basis. Read them individually, and
compare methods on the same image rather than reading one value as an absolute
error budget. Add `--union-mask` to score every input over one identical pixel
set when the inputs are runs of the same file that differ only in `bg_method`.

### Comparing two processing conditions

Deciding between two settings means running both on the same inputs and
comparing. `bgcompare` pairs the bundles by filename, scores both over one
identical pixel set, and writes an image panel per file:

```powershell
python cli.py bgcompare results_trendfill results_spline1d --output-dir compare --csv compare.csv
```

Two things are always reported, and neither is optional, because omitting
either is how a wrong conclusion gets stated with confidence:

- **The fiber population is split** into real fibers (`--min-fiber-um`, 1 µm by
  default) and shorter fragments. A worse setting usually *adds* short,
  sub-nanometre false detections rather than degrading the real fibers, so a
  median pooled over everything collapses while every real fiber is untouched.
  On one bundled scan, `mask_dilation` 3 → 12 looks like a −85% height collapse
  pooled, and is −1.4% on fibers ≥1 µm with 160 spurious fragments added.
- **The calibrated, binarized and skeletonized images are rendered** side by
  side at a fixed display range. A fiber count of 2 versus 8 reads as "the
  fibers were lost" until the images show both fibers intact.

### Command-line fiber measurement

The per-fiber measurements shown by GUI04 are available through `measure`, and
the skeleton-pixel heights used by GUI03 are available through `heights`.
Both commands use `lib.measure`, the same analysis layer as the GUIs. A
complete, unfiltered GUI04 export uses the same CSV writer as `measure` and is
byte-identical for the same bundle and scale; an active GUI04 height filter
intentionally exports only the filtered fiber portions.

```powershell
# Per-fiber statistics (length, height median/max, endpoints, kinks).
# --scale-um is optional: when omitted, the scan size recorded in each bundle
# is used. Pass it explicitly for older bundles that have no recorded scan size.
# The pixel size is resolved per axis, so add --scale-y-um for rectangular scans.
python cli.py measure results\*.b2z
python cli.py measure results\*.b2z --scale-um 2.0
python cli.py measure results --scale-um 2.0 --output-dir stats
python cli.py measure results\*.b2z --scale-um 5.0 --scale-y-um 2.5
# Cut every bundle at the largest of their length floors, and count kinks at
# an interior-angle threshold of 160 degrees instead of the analysis one.
python cli.py measure results --length-floor common --kink-threshold-deg 160

# Skeleton-pixel heights (the data behind the GUI03 height histogram).
python cli.py heights results --output heights.csv
```

`measure` writes one `<stem>_fibers.csv` per bundle with columns `index`,
`length_nm`, `height_median_nm`, `height_max_nm`, `ep_count`, `kink_count`,
`kink_angles_deg` (semicolon-separated degrees), `straightness`,
`height_p90_nm`, `apparent_width_nm`, `width_measured` (1 when the width was
read from the fiber, 0 when the fallback was used), `line_reliable_fraction`,
`unjudged_count`, `touches_frame`, `cut_end_count`, `frame_weight`,
`unjudged_bridge_count` (bends not judged because their window reaches a
connection bridge), and `bridge_excluded_nm` (the length the bridges took out of the kink
density's divisor). `measure` applies no connection, so it writes these two as 0;
they are filled for connected fibrils in GUI04's export. Earlier column sets are read back. `heights` prints a
per-bundle summary and optionally writes a long-format CSV (`bundle`,
`height_nm`) for regrouping and re-binning in external tools. Folder
arguments expand to all bundles directly inside the folder.

### Running tests

The test suite uses pytest and runs in parallel through pytest-xdist
(`pyproject.toml` sets `-n auto`), so both packages are required — the
editable `[dev]` install above provides them. Unit tests run on small
synthetic inputs; the integration and strict-regression tests process bundled
real scans and compare their outputs against recorded baseline values.

```powershell
python -m pip install pytest pytest-xdist
python -m pytest tests/
python -m pytest tests/ -m "not slow"   # skip the real-scan integration test
```

The GUI tests build each plugin's window and drive GUI01 through a full batch
run, so they need a display. On Windows and on any desktop session they run as
part of the suite above; on a headless machine they skip themselves. CI runs
them on Linux under a virtual framebuffer:

```bash
xvfb-run -a python -m pytest tests/
```

### How the analysis works

[`docs/algorithms.md`](docs/algorithms.md) explains what the four preprocessing
stages — background calibration, binarization, skeletonization, and kink
detection — actually do, what each parameter changes, and why each decision was
made, with references into the source. Read it when you need to justify a
number this software reports rather than only reproduce it.
[`docs/algorithms.ja.md`](docs/algorithms.ja.md) is the Japanese counterpart.

[`docs/validation.md`](docs/validation.md) collects what the stages did on the
bundled scans and on synthetic data, and which of those results several
defaults were chosen by. Every number there describes the data it was measured
on, not the algorithm. [`docs/validation.ja.md`](docs/validation.ja.md) is the
Japanese counterpart.

The document is kept in step with the code mechanically:
`tests/test_algorithm_docs.py` verifies that every symbol it names still
exists, that every analysis parameter is documented, and fingerprints the four
algorithm modules so a change to what they compute fails the test suite until
the explanation has been reviewed.

[`docs/history.md`](docs/history.md) follows the same stages and the fiber
centerline from version 1.0.0 to commit `c43409b`, and shows on the bundled
scans what each change did; kink detection is scored against the kinks two of
the authors marked by hand. Read it when results differ between versions of
this software. Its figures, and the measurements behind its statements, come
from `scripts/make_history_figures.py`.
[`docs/history.ja.md`](docs/history.ja.md) is the Japanese counterpart.

### API documentation

The modules in `lib/` are documented with Sphinx, which renders their
docstrings into an API reference, alongside the algorithm document above. The
published version is built from `main` by `.github/workflows/docs.yml` and
served from GitHub Pages.

To build it locally, install the `docs` extra and run Sphinx **from the `docs/`
directory** — the working directory matters, because `docs/docutils.conf` is
what allows inline markup to sit next to Japanese text in the bilingual
docstrings:

```powershell
python -m pip install -e ".[docs]"
cd docs
python -m sphinx -b html . _build/html
```

The entry point is then `docs/_build/html/index.html`.

## Data Format

The current analysis output is a single `.b2z` bundle per input file. Bundles
are written by `lib/blosc2_io.py` using `blosc2.TreeStore`. The layout is
documented below so the bundles can be read without this project's code, and
`cli.py export` converts them to standard formats (see the end of this
section).

GUI01 writes these array keys:

| Key | Shape | Content |
|---|---|---|
| `calibrated` | `(H, W)` | Background-corrected AFM height image, floating point, in nm. |
| `binarized` | `(H, W)` | Binary nanofiber mask (nonzero = fiber). |
| `skeletonized` | `(H, W)` | Skeletonized fiber image (nonzero = centerline). |
| `bp` | `(H, W)` | Branch-point mask on the skeleton (nonzero = branch point). |
| `ep` | `(H, W)` | Endpoint mask on the skeleton (nonzero = endpoint). |
| `kp` | `(2, N)` | Kink-point pixel coordinates; see the convention below. |
| `dp` | `(2, M)` | Polyline vertices the kink rule of format 1.0 judged kinks at; written empty (`M` = 0) from format 1.1, whose rule does not decompose the line. |
| `ka` | `(N,)` | Kink interior angles in radians, one per `kp` column: the angle between the two arms read beside the bend, beyond the half width the probe rounds the apex over (see `docs/algorithms.md`, §4.3). |
| `ke` | `(N,)` | Excess turning each kink was judged by, in radians, one per `kp` column: the turning within ±0.75 W beyond what the fiber's own curvature on the flanks accounts for. Written from format 1.1. |
| `up` | `(2, K)` | Bends the kink rule measured within 1.5 apparent fiber widths of a fiber end, where it does not judge them; see the convention below. GUI04 draws them as grey hollow circles and never counts them. Written from format 1.1. |
| `wp` | `(2, B)` | Bends whose excess turning reached the search floor but not the kink threshold, where kinks are judged; see the convention below. Not kinks: they let another threshold be applied when the bundle is measured. Written from format 1.6. |
| `wa` | `(B,)` | Interior angle of each `wp` bend in radians, read as for a kink. Written from format 1.6. |
| `we` | `(B,)` | Excess turning of each `wp` bend in radians. Written from format 1.6. |
| `original` | `(H+1, W+1)` | Raw height image in nm; present only when saving the original was requested. |

All image-like arrays in one bundle share the same `(H, W)` shape. The
background calibrator trims one pixel per axis, so `H` and `W` are one less
than the raw input size (and one less than `original` when present).

Coordinate convention: `kp[0]`, `dp[0]`, `up[0]` and `wp[0]` hold x (column) indices,
and `kp[1]`, `dp[1]`, `up[1]` and `wp[1]` hold y (row) indices — 0-based pixel positions in the
`calibrated` image. For example, `calibrated[kp[1][i], kp[0][i]]` is the
height at the i-th kink.

Each bundle also stores root metadata (blosc2 `vlmeta`):

| Key | Content |
|---|---|
| `params` | Analysis-parameter dictionary, identical to `<input_stem>_param.json`. Read back for `kinkangle_deg` (see below), and for `kink_decompose_px` on a bundle of format 1.0; the remaining fields are provenance. |
| `version` | Bundle format version (currently `"1.7"`, whose cross-sections are sampled symmetrically about the track point and climbed to the fiber's crest without preferring one side of the section, so the centerline, and every curvature and kink read from it, do not depend on the direction the fiber was traced in; a `"1.6"` or older bundle was placed with the climb that prefers one side and is read that way. From `"1.6"` the kink rule searches for bends down to a fixed floor of excess turning instead of at the threshold and stores those below the threshold in `wp`, `wa` and `we`, so another threshold can be applied when the bundle is measured; a `"1.5"` or older bundle stores none and cannot. From `"1.5"` the apparent width W is read over a cross-section range that grows with the fiber, so a fiber spread over many pixels is not measured narrow; a `"1.4"` bundle was judged with the fixed ±12 px range and is read that way. From `"1.4"` W is read at the level halfway between each cross-section's base and the first maximum uphill from the track point, the fiber's own crest, so a taller neighbouring fiber does not set the level it is read at as long as the fiber has a maximum of its own; a `"1.1"` to `"1.3"` bundle was judged halfway to the cross-section's overall maximum and is read that way. From `"1.3"` the centerline and kinks are computed in the scan's physical geometry, so the angles on a scan with different X and Y pixel sizes are the specimen's; a `"1.2"` bundle was computed in pixel geometry and is read in it, a `"1.1"` bundle is measured along the half-maximum centerline, and a `"1.0"` bundle along its skeleton track until it is re-analyzed). |
| `centerline` | The centerline the kinks were judged on and the fibers are measured along, one of the `centerline_method` values. Required from format 1.2; a reader builds the fibers on exactly this line and refuses a 1.2 or later bundle that does not name a known one. |
| `weak_bend_floor_deg` | Excess turning in degrees down to which the kink rule searched for bends: 10, or the threshold's excess when that is lower. Another threshold can be applied to the stored bends only down to this floor. Written from format 1.6. |
| `software_version` | Application release that wrote the bundle. |
| `input_file` | Base name of the processed input file. |
| `input_sha256` | SHA-256 digest of the input file contents. |
| `created_utc` | Processing time as an ISO 8601 UTC timestamp. |
| `input_format` | Input interpretation. Text inputs record `kind`, `skiprows`, `n_cols`, and `encoding`; native `.gwy` inputs record `kind="gwy"` plus the selected channel id, title, and value-axis unit. |
| `spatial_calibration` | Physical scan size: `scan_size_x_um`, `scan_size_y_um`, and `source` (`input_header`, `manifest`, or `manual`). Present only when the scan size is known. |
| `apparent_width` | The apparent width W the kink rule scaled its lengths by: `median_px` over the traced components, `component_count`, and `fallback_count` with `fallback_px`, the fixed width substituted where a component's sections gave none. This is the physical scale the bundle's kinks were judged at. |
| `pixel_lengths_nm` | Present only in bundles written by 2.0.x when the scan size was known: what each pixel-unit setting amounted to in nanometres on that scan. Not written by this release and ignored by readers; the same values follow from `params` and `spatial_calibration`. |

The provenance keys (`software_version`, `input_file`, `input_sha256`,
`created_utc`, `input_format`, `spatial_calibration`, `apparent_width`,
`pixel_lengths_nm`) are optional: bundles
written by older releases lack them, and readers must not require them. When
`spatial_calibration` is present, `measure` and GUI04 default the scale to its
recorded value, so fiber lengths are reproducible from the bundle alone.

The kink thresholds in `params` are read back rather than treated as pure
provenance. GUI04 recomputes kink points whenever it builds a track the bundle
does not contain — a fibril reconnected from fragments, or a sub-fiber cut out
by the height filter — and those fibers are then displayed and measured beside
fibers whose kinks came straight from the bundle. Taking `kinkangle_deg` from
the bundle keeps one rule in one image. `kink_decompose_px` no longer affects an
analysis; a bundle of format 1.0 still applies the value it recorded when GUI04
rebuilds a fibril in it, because that bundle was judged by the earlier polyline
rule (see `docs/algorithms.md`, §4.6). A bundle written before a threshold was
recorded simply lacks it, and the analysis then falls back to the value that
run used.

GUI01 also writes `<input_stem>_param.json` for analysis parameters. The raw
AFM image is not duplicated in the bundle by default because it can be
reloaded from the source input file.

### Exporting bundles to standard formats

`.b2z` is a project-specific container. To use analysis results outside this
project, export bundles to standard formats:

```powershell
python cli.py export results\*.b2z                # one .npz archive per bundle
python cli.py export results\*.b2z --format csv   # one CSV file per array key
```

Both formats are accompanied by a `<stem>_meta.json` sidecar holding the
bundle metadata. NumPy `.npz` archives can be read with standard tooling from
Python, MATLAB, R, and Julia.

## Architecture

The application separates GUI plugins from the reusable modules they call:

- `Main.py` launches GUI plugins discovered in `guis/`.
- `guis/` contains the user-facing tkinter tools.
- `lib/` contains AFM I/O, background calibration, segmentation,
  skeleton cleanup, kink detection, fiber containers, bundle I/O, translation,
  and shared UI helpers.

GUI01 writes one compressed `.b2z` bundle per analyzed input file. Downstream
GUIs read those bundles directly.

## Selected Directory Structure

```text
AFM_Nanofiber_Analyzer/
|-- Main.py
|-- cli.py
|-- babel.cfg
|-- build.py
|-- check.py
|-- prepare_translate_catalogs.py
|-- pyproject.toml
|-- requirements.txt
|-- requirements.lock.txt
|-- requirements-ml.txt
|-- run_venv.bat
|-- run_conda.bat
|-- run_venv.sh
|-- run_conda.sh
|-- guis/
|   |-- GUI00_Format_Converter.py
|   |-- GUI01_Image_Preprocessor.py
|   |-- GUI02_PlotProfiler.py
|   |-- GUI03_Fiber_Morphology_Statistics.py
|   |-- GUI04_Tracking_fiber.py
|   |-- GUI05_ML_Model_Trainer.py
|   |-- GUI06_ML_Model_Compare.py
|   |-- GUI07_ML_Connect_Annotator.py
|   |-- GUI08_ML_Mask_Annotator.py
|   `-- __init__.py
|-- lib/
|   |-- afm_io.py
|   |-- bg_calibrator.py
|   |-- bg_calibrator_shimadzu.py
|   |-- bg_mask_filter.py
|   |-- blosc2_io.py
|   |-- bundle_schema.py
|   |-- fiber.py
|   |-- fiber_tracking_image.py
|   |-- gwy_convert.py
|   |-- gwy_io.py
|   |-- imp_tools.py
|   |-- kink_detector.py
|   |-- measure.py
|   |-- ml_connect_dataset.py
|   |-- ml_connect_features.py
|   |-- ml_connect_labels.py
|   |-- ml_dataset.py
|   |-- ml_features.py
|   |-- ml_mask_labels.py
|   |-- ml_model.py
|   |-- ml_schema.py
|   |-- ml_train.py
|   |-- pipeline.py
|   |-- processed_image.py
|   |-- segmenter.py
|   |-- skeletonizer.py
|   |-- translator.py
|   |-- ui_tools.py
|   `-- __init__.py
|-- tests/
|-- locale/
|   |-- English/
|   |   `-- LC_MESSAGES/
|   |-- Japanese/
|   |   `-- LC_MESSAGES/
|   `-- Chinese/
|       `-- LC_MESSAGES/
|-- assets/
|   `-- afm_symbol.png
|-- figures/
|   |-- gui01.png
|   |-- gui02.png
|   |-- gui03.png
|   |-- gui04.png
|   |-- guis.png
|   `-- pipeline.png
|-- README.md
`-- README.ja.md
```

Windows `.bat` helper scripts are intentionally kept ASCII-only. Japanese
comments in UTF-8 batch files can be misread by `cmd.exe` under the system code
page and executed as garbled commands, so Japanese maintenance notes belong in
Markdown documentation such as this README's Japanese counterpart, `README.ja.md`.

## Core Modules

| Module | Main contents |
|---|---|
| `lib/afm_io.py` | Text/CSV AFM loader with automatic header, column, and encoding detection, explicit format override, and layout-consistency verification. |
| `lib/bg_calibrator.py` | `BGCalibrator`, with `trendfill`, `tophat`, and `spline1d` background methods (`inpaint` is the retired name for `trendfill` and is still accepted in saved parameter files; `spline2d` was removed after 1.0.0). |
| `lib/bg_calibrator_shimadzu.py` | Compatibility shim keeping the historical `BG_Calibrator_shimadzu` name importable. |
| `lib/bg_mask_filter.py` | Apply the background stage's fiber-mask cleanup (small-component removal, then dilation) to an externally produced mask, so a background-mask model's prediction can be compared with the classical mask at the stage the pipeline actually uses. |
| `lib/blosc2_io.py` | Blosc2 array storage and `.b2z` TreeStore bundle helpers. |
| `lib/bundle_schema.py` | Executable `.b2z` contract: required keys, array shapes, value ranges, units, coordinate convention, and format version, with `validate_bundle` enforcing them at write and load time. |
| `lib/connect_selection.py` | Fiber-connection results stored in `<stem>_connect.json` beside the bundle: written by GUI04, applied by `lib/measure.py`. What is stored is which fragments are joined, in what order and orientation — named by anchor pixels, with a fingerprint of the skeleton they were found on, so a re-analyzed bundle is refused rather than measured against a plan describing a skeleton it no longer has. Whether a join was automatic or manual is deliberately not recorded. |
| `lib/fiber.py` | Immutable `Fiber` dataclass for fiber geometry, height profile, kink indices, and endpoint indices. |
| `lib/fiber_connector.py` | Reconnection of skeleton fragments split at crossings/branches into whole fibrils, split into a search (`plan_from_auto_connect`) and a construction (`build_connected_fibers`) so the decision the search reaches can be stored and rebuilt without searching again. `connection_candidates` backs GUI04's manual connection. |
| `lib/group_compare.py` | Between-group comparison for GUI03: Mann-Whitney U with Holm correction over all pairs and two-sample KS, plus Cliff's delta as an effect size that does not grow with sample size. |
| `lib/fiber_selection.py` | Manual fiber exclusions stored in `<stem>_excluded.json` beside the bundle: written by GUI04, applied by `lib/measure.py`. An exclusion is an anchor pixel on the excluded fiber's track rather than a list index, so it keeps its meaning when fiber connection renumbers the list. |
| `lib/fiber_tracking_image.py` | `FiberTrackingImage`, used by GUI04 to rebuild and track fibers from GUI01 bundle outputs. |
| `lib/gwy_convert.py` | Conversion of files this software cannot read into `.gwy` through Gwyddion's `gwyconvert` (optional `convert` dependency), shared by GUI00 and `cli.py convert`: extension-based selection, `<original file name>_converted.gwy` output, skipping of existing outputs, and rejection of results without a length-unit channel. |
| `lib/gwy_io.py` | Lazy-loading reader for native, multi-channel Gwyddion `.gwy` files, including channel selection, length-channel conversion to nm, and scan-size extraction. |
| `lib/imp_tools.py` | Skeleton morphology helpers, endpoint/branch-point detection, line tracing, and path-distance conversion. |
| `lib/kink_detector.py` | `KinkDetector`, which detects kink points from tracked skeleton components. |
| `lib/measure.py` | GUI-independent fiber measurement on `.b2z` bundles: `measure_bundle`, per-fiber `FiberStats`, `collect_fiber_stats` (per-fiber statistics over many bundles), `collect_skeleton_height_profiles` (tracked heights with the contour length each point represents), `isolated_fiber_flags` (which fibers touch no other fiber), skeleton-height collection, and the CSV writers shared by GUI03/GUI04 and `cli.py`. |
| `lib/ml_connect_dataset.py` | Build fragment-pair training datasets from bundles and their label sidecars, with per-image grouping. Only decided candidates become samples. |
| `lib/ml_connect_features.py` | Order-independent feature extraction for a candidate fragment-end pair, including height sampled along the gap -- the evidence the classical distance-and-angle rule never uses. |
| `lib/ml_connect_labels.py` | Executable contract for the connection-label sidecar: verdict vocabulary, skeleton binding by hash, and validation. Depends only on the standard library and NumPy. |
| `lib/ml_dataset.py` | Build per-pixel training datasets from `.b2z` bundles for each ML task (binarization, background mask, background surface), with per-image grouping, class balancing, and the one-pixel raw/processed alignment. Depends only on NumPy and the pipeline (no scikit-learn). |
| `lib/ml_features.py` | Per-pixel multi-scale feature extraction (smoothed height, gradient, Laplacian, Hessian eigenvalues) with per-image robust normalization, shared by the ML preprocessing stages. |
| `lib/ml_mask_labels.py` | Executable contract for the mask-correction sidecar: the three-valued edit layer, binding to the corrected image by hash and to the base mask by name, and validation. Stores the difference from the pipeline's mask rather than a finished mask, so a human-judged pixel stays distinguishable from an unexamined one. Depends only on NumPy and `lib/blosc2_io.py`. |
| `lib/ml_model.py` | Save, load, and run model files (one extension per task): export a trained classifier to ONNX, pack it with its manifest, and run ONNX inference. Verifies the manifest, ONNX SHA-256, and feature spec on load; imports the ML runtime lazily. |
| `lib/ml_schema.py` | Executable model-file contract: archive layout, manifest keys, task/framework vocabularies, the per-task file extensions, and `validate_manifest`. Depends only on the standard library. |
| `lib/ml_train.py` | Train and group-aware cross-validate the decision-tree models (`RandomForest` / `HistGradientBoosting`), as a classifier or, for the background surface, a regressor; scikit-learn is a training-only dependency. |
| `lib/pipeline.py` | `ProcParams` parameter schema, stage construction, and `process_file`, the GUI-independent pipeline driver shared by GUI01 and `cli.py`; the `.b2z` contract itself lives in `lib/bundle_schema.py`. |
| `lib/processed_image.py` | `ProcessedImage`, the container passed through the GUI01 preprocessing pipeline. |
| `lib/segmenter.py` | `Segmenter`, which builds binary nanofiber masks from calibrated AFM images. |
| `lib/skeletonizer.py` | `Skeletonizer`, which thins segmented masks, prunes branches, and labels skeleton components. |
| `lib/translator.py` | gettext language selection helpers. |
| `lib/ui_tools.py` | Shared tkinter, matplotlib, logging, dialog, and export helpers used by the GUI plugins. |

## Adding a GUI Plugin

1. Add a Python file under `guis/`.
2. Define a literal `PLUGIN_INFO` dictionary near the top of the file.
3. Define a typed `main() -> None` entry point.

Example:

```python
PLUGIN_INFO = {
    "name": "My Tool",
    "description": "Short launcher-facing description.",
}


class App(tk.Tk):
    ...


def main() -> None:
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
```

`Main.py` discovers plugin files automatically. `PLUGIN_INFO` values must remain
plain literals because the launcher reads them with `ast.literal_eval()`.
Plugin names are shown as fixed English strings. Plugin descriptions are also
plain literals in the plugin file, but `Main.py` passes them through gettext
after AST parsing so they can be translated through the locale catalogs.
Do not insert `\n` in `PLUGIN_INFO["description"]` only to tune launcher line
wrapping. Keep the description as natural text; the launcher UI is responsible
for wrapping it. Splitting the Python string literal across source lines is fine
as long as it does not add an actual newline to the value.
When changing `PLUGIN_INFO["description"]`, refresh the translation catalogs so
the corresponding `msgid` is available to translators.

`PLUGIN_INFO` may also define an optional numeric `order` key. The launcher
sorts buttons by this value (smaller first); plugins without `order` appear
after the ordered ones, in filename order. Unknown `PLUGIN_INFO` keys are
ignored for forward compatibility. The plugin contract — a literal
`PLUGIN_INFO` with non-empty `name` and `description` strings, a top-level
`main()`, an `if __name__ == "__main__":` guard, and no GUI launch at import
time — is enforced by `tests/test_plugins.py`, so a violating plugin fails the
test suite instead of degrading silently in the launcher.

## Development Utilities

- `check.py` scans Python imports and writes `requirements.txt`; `--verify`
  reports drift between code imports, `pyproject.toml`, and the installed
  environment, and `--pin` regenerates `requirements.lock.txt` after the
  consistency checks and the test suite pass.

  ```powershell
  python check.py            # regenerate the loose requirements.txt
  python check.py --verify   # CI-style check: code imports vs pyproject vs environment
  python check.py --pin      # re-lock requirements.lock.txt after all checks and tests pass
  ```

  `--verify` exits nonzero when an import is missing from `pyproject.toml`
  dependencies (or vice versa), when a scanned dependency is not installed, or
  when `pip check` reports version conflicts. `--pin` runs those same checks
  plus the pytest suite, and rewrites `requirements.lock.txt` only when
  everything passes, so the lock file always records a version set that the
  tests have actually validated.
- `build.py` verifies imports, collects PyInstaller materials, writes
  `Main.auto.spec`, runs PyInstaller, and copies project resource folders.
- `prepare_translate_catalogs.py` refreshes gettext catalogs, extracts plugin
  descriptions, and removes obsolete translation entries.

## Known Limitations

- Text/CSV values without a recognized value-unit header are assumed to be
  nanometers. Gwyddion Export Text files with a supported length-unit header
  are converted automatically; other unitless exports must be converted before
  loading.
- Single-column (Bruker NanoScope) exports must contain a perfect-square number
  of height values, because the data is reshaped to a square `(s, s)` image.
- Length measurements require a physical scan size from the input metadata or
  the GUI/CLI. GUI01 requires one before processing; `cli.py measure` fails
  clearly if neither the bundle nor `--scale-um` supplies it. GUI02 and GUI04
  keep their current editable scale for older inputs that lack recorded
  calibration, so users must verify or replace that value.
- The background calibration and default parameters were developed and tuned on
  Shimadzu SPM-9600 scans. Other instruments are supported, but may need
  parameter adjustment for good segmentation and skeletonization.
- The background methods work in fixed pixel lengths, so on a scan whose
  fibers span many pixels they can subtract part of each fiber's height as
  background; when fibers span about three times their usual pixel width,
  the default settings may detect no fiber at all. GUI01 and `cli.py process`
  warn when an analysis lies outside the limits each method was checked to,
  when part of the fibers' relief is measured in the subtracted background, or
  when no fiber width could be measured (see the Image Preprocessor section
  above).
- Pixel noise biases two measurements of wide fibers. A fiber's height is the
  crest of each cross-section, the largest of the samples near its top, so it
  reads high by more the noisier the scan and the wider the fiber: on synthetic
  2 nm fibers about 0.03 nm at 0.05 nm noise and 0.18 nm at 0.2 nm noise, 24 px
  wide. On fibers 24 and 32 px wide, 0.15 nm of noise made the measured apparent
  width half or less, which also rescales the centerline placement and the kink
  rule. Scans whose noise is small against the fiber height are measured
  closely, and GUI01 and `cli.py process` warn when the typical fiber height is
  less than 20 times the pixel noise; see
  [Evaluation on particular data](docs/validation.md) §4.15–§4.17.
- The angle stored for a kink is read between two arms whose centres lie two
  apparent widths apart, and the fiber's own turning between them is not
  subtracted. On a fiber that curves around the kink, the angle therefore reads
  sharper where the fiber curves the same way as the kink and blunter where it
  curves the opposite way, by about two apparent widths divided by the radius
  (in radians): on synthetic corners placed on fibers curving at a radius of
  40 px, with an apparent width of 5.75 px, 17° sharper and 19° blunter.
  Whether a bend is a kink does not depend on it, because the kink rule
  subtracts the fiber's own curvature before it judges. On the bundled scans the
  median of this turning over all kinks was 0°, and the kinks where it was
  largest lay at crossings, on faint strands and tangles, and where a fiber runs
  into background texture, rather than on smoothly curving fibers; see
  [Evaluation on particular data](docs/validation.md) §4.5.
- At the default `low_threshold` (1.8 nm; GUI01's "Height threshold to remove
  low-height components") the analysis measures the main, thicker fibrils.
  Binarized components whose maximum height stays below it are removed, and on
  the bundled scans most of them were thin strands the authors judged to be
  fibrils peeled from the thicker ones. To measure such strands, lower
  `low_threshold`. Only strands that the earlier binarization steps keep as
  components are then added, and scan-line streaks and glitch pieces are added
  with them; exclude those in GUI04. A low strand joined to the end of a kept
  fiber becomes part of that fiber and can only be excluded with it. See
  [Evaluation on particular data](docs/validation.md) §2.7.
- Binarization removes components shorter than a fixed number of pixels, so
  the shortest fiber an analysis keeps is longer, in nanometers, on a coarser
  scan, and length distributions of scans at different pixel sizes start at
  different lengths. GUI03 cuts every compared group at the largest of the
  bundles' floors by default, and `cli.py measure --length-floor common` does
  the same. The floor is taken at each bundle's median apparent width, so a
  fiber narrower than the median can still be lost somewhat above it; see
  [Evaluation on particular data](docs/validation.md) §2.8.
- Kinks are counted at the threshold each bundle was analyzed with, so bundles
  analyzed at different `kinkangle_deg` values are not compared on the same
  rule unless a common threshold is applied (GUI03's kink threshold,
  `cli.py measure --kink-threshold-deg`). That is possible only for bundles of
  format 1.6 or later, and only down to the excess turning the bends were stored down to
  (10° unless the analysis threshold asked for less); re-analyze older bundles.
- The graphical tools require a working Tk installation and are primarily
  developed and tested on Windows; the CLI and library are platform-independent.
- The `.b2z` bundle is a project-specific container. Use `cli.py export` to read
  results in other environments (NumPy `.npz` or CSV).

## Getting Help and Support

- **Bug reports and feature requests:** open an issue on the
  [issue tracker](https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer/issues).
- **Questions and usage help:** see
  [CONTRIBUTING.md](CONTRIBUTING.md#getting-help-and-support) for where to ask.
- When sharing a problem, please avoid attaching unpublished research data to
  public issues; a description of the file format is usually enough to
  reproduce loading problems.

## Citation

If you use this software in your research, please cite it as:

```bibtex
@software{afm_nanofiber_analyzer,
  author    = {Kiyoto, Shingo and Ito, Tomoki and Mayumi, Keita and Kobayashi, Kayoko},
  title     = {AFM Nanofiber Analyzer},
  year      = {2026},
  version   = {2.0.1},
  url       = {https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer}
}
```

### Related publications

The precursor scripts that this toolkit packages and extends were used in the
following studies by the authors, which illustrate the AFM-based nanofiber
analyses it supports:

- Ito, T., Daicho, K., Fujisawa, S., Saito, T., & Kobayashi, K. (2022).
  Atomic-scale dents on cellulose nanofibers: the origin of diverse defects in
  sustainable fibrillar materials. *Nanoscale Horizons*, 7, 1186–1191.
  <https://doi.org/10.1039/D2NH00355D>
- Ito, T., Daicho, K., Fujisawa, S., Saito, T., & Kobayashi, K. (2025).
  Defectless and uniform single-crystallite dispersions of sustainable wood
  nanocellulose with a regulated right-handed twist periodicity.
  *Nano Letters*, 25, 6085–6091.
  <https://doi.org/10.1021/acs.nanolett.4c06483>
- Mayumi, K., Ito, T., Kiyoto, S., Wada, M., & Kobayashi, K. (2026).
  Cross-sectional dimensions of tunicate nanocelluloses: broad size
  distribution and their origins. *Cellulose*, 33, 3903–3914.
  <https://doi.org/10.1007/s10570-026-07059-3>

## Authors

| Name | Contributions |
|---|---|
| Shingo Kiyoto | Packaging, Release preparation, Documentation, Feature implementation, Validation |
| Tomoki Ito | Core implementation (lead) |
| Keita Mayumi | Feature implementation, Validation |
| Kayoko Kobayashi | Conceptualization, Software initial implementation |

The original core codebase was implemented by Tomoki Ito, and the current
software builds upon it.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for
details.

The overview artwork in `assets/afm_symbol.png` was generated with ChatGPT
(OpenAI).

## Acknowledgements

The background calibration workflow includes methods developed for Shimadzu
SPM-9600 AFM data. Related AFM image-processing work is available at
<https://github.com/terio0819/Image-processing-of-AFM-image>.
