# Image Preprocessor (GUI01)

Image Preprocessor analyzes AFM height images. Each scan goes through
background calibration, binarization, skeletonization and kink detection, and
the result is saved as a `.b2z` bundle, which every other tool reads. What each
stage computes, and what each setting changes, is explained in
[algorithms.md](../algorithms.md).

![Image Preprocessor after analyzing a folder of two scans: the file list with
the scan size of each file, and the Original, Calibrated, Binarized and
Skeletonized images of the selected scan with its kink points
overlaid.](images/gui01.png)

## Opening a folder

Start **Image Preprocessor** from the launcher and press **Select Folder**.
Every `.txt` and `.gwy` file directly inside the folder is listed in the file
list. GUI00's **Open in GUI01** opens a folder the same way.

The file list has one row per file:

| Column | Content |
|---|---|
| **File Name** | The input file. Selecting this cell shows the file in the preview. |
| **X (µm)**, **Y (µm)** | The scan size, editable (see below). |
| **Stripe noise** | The share of scan lines displaced by feedback glitches (see below). |
| **Scan lines** | The scan lines to analyze, editable; empty means the whole image. |
| **Status** | **Not Analyzed**, **Analyzing** or **Analyzed**. |
| **Processing Time** | Seconds the last analysis took. |

A file whose bundle already exists is listed as **Analyzed**.

## Setting the scan size

Every length the software reports is computed from the scan size, so each file
needs one before it is analyzed. When the folder is opened it is filled in
automatically: from the bundle for a file already analyzed, otherwise from the
file's header (the `SizeX` / `SizeY` of a Shimadzu export, the size comments of
a Gwyddion text export, or the channel size of a `.gwy` file). A file with
neither is left empty, and the log says how many are.

To set it by hand:

- Type into the **X (µm)** and **Y (µm)** cells, or paste a column of values
  from a spreadsheet. A blank Y means the scan is square (Y = X).
- Or type X and Y into the entries under the list and press
  **Apply to selected** or **Apply to all**.
- Or press **Load scale table (CSV)** and choose a CSV file with a header row,
  a `filename` column, and either a `scale_um` column or the two columns
  `scale_x_um` and `scale_y_um`. File names match with or without the
  extension, for example:

  ```
  filename,scale_x_um,scale_y_um
  TunicateACTOCCNF.txt,5,5
  ```

An analysis does not start while a file to be analyzed has no scan size; the
error lists those files.

## Analyzing

1. Press **Settings** to check the analysis settings (next section). The
   defaults suit most scans.
2. Press **Analyze All**, or select rows and press **Analyze**.
3. The progress bar under the log shows the file and the stage being analyzed.
   **Stop** stops the batch after the current file.

When **Overwrite Analyzed Files** is cleared, files already analyzed are
skipped, and the log says so for each of them; when it is checked, they are
analyzed again.

Each analysis writes two files beside its input:

- `<input file name without extension>.b2z`: the bundle holding the analysis
  results.
- `<input file name without extension>_param.json`: the settings it was
  analyzed with.

After each file the log may warn that the background calibration may have
lowered the fiber heights, naming the setting to try instead, or that the
pixel noise is large against the fiber height. The Details section
below explains both warnings.

## Settings

![The Settings dialog: the analysis settings grouped by stage, each with its
description; the settings the selected background method does not use are
dimmed.](images/gui01_settings.png)

**Settings** opens the analysis settings, grouped by stage. A change applies
from the next analysis on. Only the settings that the selected `bg_method`
uses can be edited; the others are dimmed.

| Button | Action |
|---|---|
| **Save Settings** | Saves the settings to a JSON file. |
| **Load Settings** | Loads settings from a JSON file. The `_param.json` written beside a bundle is such a file, so an earlier analysis can be repeated with its settings. |
| **Save Current Values as Defaults** | Makes the current values the ones the window starts with (asks first). |
| **Restore Initial Values** | Returns every value in the dialog to the software's defaults (asks first). The values the window starts with change only with **Save Current Values as Defaults**. |

The dialog also holds the step height counted as a feedback glitch
(**Stripe-noise screening**) and **Save original data during analysis**, which
stores the raw height image in the bundle as well.

## Looking at the results

Selecting a cell in the **File Name** column shows that file on the right:
the raw image (**Original**), the background-corrected height
(**Calibrated**), the binarized fibers (**Binarized**) and the skeleton
(**Skeletonized**).

- **Overlay** marks points on the skeleton: end points (`EP`, blue), branch
  points (`BP`, red), kink points (`KP`, cyan) or decomposition points
  (`DP`, orange).
- **vmin** and **vmax** set the height range of the color scale.
  **Show Title**, **Show Scale**, **Axis Tick Unit** and **Font Sizes…**
  change the figure.
- **Save Image** saves the preview with its four images; **Individual View**
  opens one stage in a window of its own, with its own color range.

## Scans with stripe noise

When the feedback loop of the microscope is briefly lost, whole scan lines are
displaced. Several analysis steps take a threshold from statistics over the
whole image, so one such band can affect detection in the rest of the image.
When a folder is opened, every scan is screened for them:

- **Stripe noise** shows the share of scan lines affected; a scan with any is
  highlighted.
- The log lists the scan-line ranges free of glitches.
- The affected lines are shaded in cyan on the **Original** image.

The screening only reports; it changes nothing that is analyzed. To leave the
disturbed lines out, analyze only the clean ranges:

![The file list after Split by stripe noise: the higher-plant scan is listed as
two entries, scan lines 0-817 and 834-1024, each not yet analyzed, and the
affected scan lines are shaded on the Original image.](images/gui01_split.png)

1. Select the scan and press **Split by stripe noise**. With no row selected,
   every scan with stripe noise is split. Each clean range becomes an entry of
   its own, with its range in **Scan lines** and its own Y size.
2. Adjust the ranges if needed by editing the **Scan lines** cells. Scan lines
   are numbered from 0, and `473-696` covers lines 473 to 695; several ranges
   are separated by commas and must not overlap. An empty cell analyzes the
   whole image.
3. Analyze the entries. Each range is analyzed as an image of its own and saved
   as `<input file name without extension>_r<start>-<end>.b2z`.

**Undo split** returns the entries to one entry for the whole image, and asks
whether to delete the bundles the split entries produced (keeping them is the
default).

## Opening the results in other tools

| Button | Opens |
|---|---|
| **Open in GUI02**, **Open in GUI04**, **Open in GUI06** | The bundle shown in the preview, in Plot Profiler, Fiber Tracker or Bundle Editor. |
| **Analyze in GUI03** | Fiber Morphology Statistics, with every bundle in the folder registered in its first group. |
| **Open in GUI05** | Thumbnail Viewer, with every bundle in the folder. |
| **Open Output Folder** | The folder in the file manager. |

Each press opens a new window. The buttons are unavailable while an analysis
runs, the two at the head of the list while no file has been analyzed, and the
three above the preview while the preview shows nothing.

**Save Log** saves the log as a text file. `cli.py process` runs the same
analysis from the command line.

## Details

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
is in [Evaluation on particular data](../validation.md) §1.8, and how both
kinds of warning fared in §1.10.

The log also warns when the typical fiber height (the median calibrated height
under the skeleton) is less than 20 times the pixel noise of the calibrated
background. A fiber's height is the crest of each cross-section, the largest of
the samples near its top, so noise lifts it, and noise can make the apparent
width of a wide fiber read narrow (Known Limitations in the
README); such a scan should
be measured again with less noise against the fibers. How the limit was set, on
synthetic fibers, is in §4.15–§4.17 of the evaluation document.

The results open in the measuring tools without choosing the files again.
"Open in GUI02", "Open in GUI04" and "Open in GUI06", above the preview, open
the bundle the preview shows in Plot Profiler, Fiber Tracker or Bundle Editor.
At the head of the file list, "Analyze in GUI03" opens Fiber Morphology
Statistics with every bundle directly inside the folder registered in its first
group, where bundles to compare with are added, and "Open in GUI05" shows those
bundles in Thumbnail Viewer. Each
press opens a new window. The five buttons are unavailable while an analysis
runs, the two at the head of the list while no file in the folder has been
analyzed, and the three preview ones while the preview shows no image.
