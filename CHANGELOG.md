# Changelog

All notable changes to AFM Nanofiber Analyzer are documented in this file.

The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- A user manual in `docs/manual/` (`docs/manual/overview.md`), starting with an
  example notebook, `docs/manual/notebooks/quickstart.ipynb`, that analyzes and
  measures the bundled scans from Python with the functions the GUIs and
  `cli.py` call. It is stored without outputs, and
  `tests/test_manual_notebooks.py` runs it. Analysis results do not change.
- GUI03 warns when one group pools bundles whose length floors differ, as
  bundles of different resolution or analysis settings do, and logs the
  shortest and the longest floor: a coarser scan cannot contain the short
  fibers a finer one keeps, so the group's distribution mixes imaging
  conditions. No fiber is left out, and groups are not compared for it,
  because each specimen may be imaged at the resolution its fibers need. A
  bundle's floor is `max(h_length, area_min / W)` pixels at its pixel size, W
  being its median apparent width (`measure.length_floor_nm`), because
  binarization removes shorter components whatever their angle; on synthetic
  straight fibers every fiber at least that long was kept
  (`docs/validation.md` §2.8).
- GUI03's "枠のファイバー" setting for `contour length` has a fourth option,
  `Kaplan-Meier`, which estimates the fiber length distribution from every
  fiber with an end of its own: a fiber with both ends its own is a length seen
  whole, one cut at a crossing or by the frame at its other end is a censored
  observation, and one with no end of its own is not used
  (`measure.kaplan_meier_length_weights`, `measure.fiber_real_end_count`). On
  straight segments scattered at random and cut at crossings and the scan
  border it recovered the quartiles and 90th percentile of the true lengths
  within 2 %, where the fibers seen whole read up to 30 % short
  (`docs/validation.md` §6.3). Weighted samples are not tested between groups.
  It is offered for the `fiber` unit only. The part of the distribution beyond
  the longest fiber seen whole is not filled in: a median or quartile that
  falls there reads "> that length", the mean, standard deviation and mode are
  left blank, and the bars and the ECDF fall short of one by that share.
- The fiber CSV gains a last column, `frame_end_count` (how many of the fiber's
  skeleton endpoints lie on the frame), which the estimate needs; earlier CSVs
  still read. No measured value changes, but
  the CSV written for the same bundle is no longer byte-identical.

- GUI03 reports the effective sample size (Σw)²/Σw² of a `Miles-Lantuejoul`
  weighted length distribution in the figure and the log, and in the log the
  share of the total weight its heaviest fiber carries: the weights have no
  upper bound, and on the tunicate test scan one fiber carried 17 % of the
  weight of 46.
- GUI01 and `cli.py process` warn when the typical fiber height (the median
  calibrated height under the skeleton) is less than 20 times the pixel noise of
  the calibrated background (`pipeline.noise_warnings`, `PipelineResult.noise_warnings`).
  A fiber's height is the crest of each cross-section, the largest of the
  samples near its top, so pixel noise lifts it, and noise can make the
  apparent width of a wide fiber read narrow; on synthetic fibers with noise of
  a twentieth of the height the crest read at most 3 % high and every width
  held (`docs/validation.md` §4.15–§4.17). None
  of the bundled scans is warned. Analysis results do not change.
- The READMEs, `docs/algorithms.md` and `docs/validation.md` §4.5 state that
  the angle stored for a kink includes the fiber's own turning between the two
  arms it is read from, whose centres lie two apparent widths apart: on
  synthetic corners placed on fibers curving at a radius of 40 px (apparent
  width 5.75 px) the stored angle read 17° sharper or 19° blunter. Analysis
  results do not change.
- The READMEs and `docs/validation.md` §6.2 state that the fibers GUI04's
  「非孤立を除外」 keeps are not a fair sample of fiber lengths: among straight
  segments placed at random, the median length of the isolated ones was 9 % to
  23 % below that of all of them, the more so the denser the scene.
- The centerline each fiber is placed on is now an analysis parameter,
  `centerline_method` (GUI01's Kinkdetector group, `cli.py process
  --centerline`). The default, `half_max_025w`, is the half-maximum midpoint line
  of 2.0.0, so **results with the default settings do not change**. The seven
  lines compared while choosing it can be selected to check that choice on
  one's own images: `half_max_05w`, `skeleton_pixels`,
  `smoothed_skeleton_05w`, `smoothed_skeleton_1w`, `quarter_max`, `centroid` and
  `crest`. Kinks are judged on the chosen line and every length, height,
  curvature and kink is measured along it, so results from different lines
  are not comparable. GUI04 names a non-default line when it opens a bundle,
  and GUI03 names the lines of each group whenever one is not the default.
- GUI03 can leave fibers that reach the edge of the scan out of its
  `contour length` statistics ("枠のファイバー": `include`, `exclude`,
  `Miles-Lantuejoul`). Such a fiber continues outside the scan, so its length is
  only a lower bound; its height, curvature and kinks are unaffected by the
  setting. Because a long fiber is more likely to reach the edge, `exclude`
  alone favours short fibers, and `Miles-Lantuejoul` weights each remaining
  fiber by the inverse of its chance of fitting inside the frame. Weighted fiber
  samples are not tested between groups; at the `image` unit each
  sample is the weighted median of one scan, an unweighted value, and
  is tested. The default, `include`, gives the same results as before, and the
  figure, the log and the statistics CSV (a new last column, `reaching frame
  (%)`) report what share of each group's fibers reach the frame. The log warns
  when the bundles compared under `include` or `exclude` differ in scan size by
  more than 1 %, because how far the lengths shift depends on how long the fibers
  are against the scan.
- GUI04's fiber table marks a length that is only a lower bound with `≥`: the
  fiber reaches the frame, or has an end cut at a crossing or by the height
  filter.
- The per-fiber CSV (`cli.py measure`, GUI04's export) gains the columns
  `touches_frame`, `cut_end_count` and `frame_weight`, appended after the
  existing ones; CSVs without them still read.
- Background-estimation quality metrics (`afm_nanofiber_analyzer/bg_quality.py`), so a
  `bg_method` or parameter choice can be justified by numbers rather than by
  eye. Halo detection samples a signed cross-section perpendicular to the
  local fiber direction along the skeleton and uses no binarized mask, which
  keeps it sensitive to the *antisymmetric* halo — a trough on one flank and a
  ridge on the other — that any both-flanks-pooled statistic averages to zero.
  The halo is read at the extremum located from the cross-section's
  derivative, and its distance from the fiber is reported with it; averaging a
  band placed by a rule of thumb only partly overlaps the real feature and
  understates exactly the large halos that matter most. How far each
  cross-section reaches follows the fiber width measured from the
  cross-section itself, rather than a fixed pixel count, so the features of a
  wide fiber cannot fall outside the range that was actually sampled; when the
  image is too small to reach that far, the result reports the truncation
  instead of unsampled features. Reported alongside it: `halo_wide_nm` for a
  halo broader than the cross-section, which drags the cross-section's own
  reference level with it and would otherwise read as no halo;
  `halo_position_px` for how far the defect reaches; per-row and per-column
  stripe residual, the defect `bg_method="spline1d"` exists to remove; and
  `mask_footprint_nm`, which detects an over-dilated fiber mask imprinting its
  dilation radius on the result (excluding real substrate structure from the
  background pool makes the model unable to reproduce it, and the fiber floats
  above the background). Seven numbers in total, covering three defects that
  were each observed to occur while the other two read clean. No composite
  score is produced, because collapsing these into one number needs weights
  with no physical basis. They exist to screen which scans are worth training
  on: the ML tasks are trained against the classical pipeline's output, so a
  scan whose background correction went wrong supplies bad labels. Nothing in
  the classical pipeline calls them, so its processing speed and its outputs
  are unchanged.
- `python cli.py bgquality` reports those metrics for existing `.b2z` bundles,
  with `--csv` for a comparison table across a parameter sweep and
  `--union-mask` to score every input over one identical pixel set so runs
  that differ only in `bg_method` stay comparable.
- `python cli.py bgcompare DIR_A DIR_B` compares two processing conditions run
  on the same inputs, pairing bundles by filename. It always reports the fiber
  population split into real fibers and shorter fragments (`--min-fiber-um`),
  and always renders the calibrated, binarized and skeletonized images of both
  conditions side by side at a fixed display range. Neither is optional:
  a median pooled over a population whose composition changed measures the
  composition rather than the measurement, and a fiber count read without the
  images can suggest fibers were lost when they are intact.
- The metrics are computed on demand and deliberately not stored in the
  `.b2z` bundle. They are exactly reproducible from the arrays and parameters
  it already holds, so a stored copy would save about a second per file while
  making it possible to read back values from an older definition of the
  metrics and compare them, unmarked, against current ones. The bundle format
  and its contract are unchanged by this feature.

- GUI00 (Format Converter) and `cli.py convert` convert AFM files this software
  cannot read into `.gwy` files through Gwyddion's own file readers, without
  opening Gwyddion, so files from other instruments reach GUI01 through the
  existing `.gwy` input. Every file in the selected folder except `.txt`,
  `.csv`, `.gwy`, `.b2z`, `.json` and `.npy` is converted into
  `<original file name>_converted.gwy` beside it (the suffix keeps it from
  sharing a bundle name with a text export of the same scan, such as
  `scan.ssp.txt`); inputs whose `.gwy` already exists are skipped, and a result without a length-unit channel (an ordinary image, for
  instance) is not kept. The converter is the new optional dependency
  `convert` (`gwyddionpy-converter`, GPL-2.0-or-later), which the `run_venv` /
  `run_conda` launchers install and which is not part of the standalone build.
  Environments set up by an earlier launcher install it on their next start.
  GUI00's 「GUI01で開く」 opens the selected folder in Image Preprocessor.
  Analysis results do not change.

- GUI04's connection settings gain the checkbox 「継ぎ目の折れもキンクとして判定する」
  (`ConnectParams.judge_bridge_kinks`, on by default), saved in the
  `_connect.json` sidecar and applied by GUI03 like the rest of the
  connection. A bridge is the straight segment the connector draws across
  a gap where no fiber was observed, so its corners come from the connection
  rather than from the image. When the box is cleared, a bend whose window
  reaches a bridge is not judged: GUI04 draws it as a hollow magenta diamond
  beside the hollow grey circle of a bend next to an end, and it is counted in
  `unjudged` but not in the kinks. With the default, kinks do not change.
- GUI04's fiber view draws the centerline across a bridge dashed and shows a
  legend when the view holds a bridge or an unjudged bend.
- The per-fiber CSV gains `unjudged_bridge_count` and `bridge_excluded_nm`,
  appended after the existing columns; CSVs without them still read, as having
  no bridge.
- GUI03 warns when the bundles it compares for curvature differ in pixel size:
  curvature is averaged unsigned, so a straight fiber reads above zero by an
  amount that depends on the pixel size and the noise.
- GUI03 says in a note under the comparison table what a test at the `fiber`
  unit counts as independent: the fibers of one image are tested as independent
  samples, so the p-value shrinks with the number of fibers, and the note
  points at the `image` unit for a comparison that allows for the difference
  between places on a specimen.

- GUI01 and `cli.py process` warn after each file when the background
  calibration may have lowered fiber heights, and name the setting to analyze
  again with (`pipeline.background_warnings`, `PipelineResult.background_warnings`).
  Every length the background methods use is fixed in pixels, so on a scan
  whose fibers span many pixels part of each fiber is subtracted as
  background. The warning fires for `tophat` when `tophat_se_size` is below
  2.5 times the fibers' median apparent width, and for `trendfill` and
  `spline1d` when the fibers' flanks step little against the noise
  (`pipeline.flank_step_ratio` below 2.5 and 1.0) or the apparent width is
  above 19 px; it suggests `spline1d`, or `tophat` with `tophat_se_size` about
  three times the apparent width. GUI01's description of `tophat` says the
  same. The limits were set on zoomed copies of the bundled scans
  (`docs/validation.md` §1.8). Beside these predictions the warning measures
  the calibrated image: it fires when a tenth or more of the fibers' relief
  was subtracted as background standing above the background beside them, and
  says so when no fiber width could be measured, the state a calibration that
  removed the fibers leaves (`docs/validation.md` §1.10). Analysis results do
  not change.
- The fiber CSV written by GUI04 and `cli.py measure` ends every row with the
  scan sizes the lengths were measured at, `scale_x_um` and `scale_y_um` (µm),
  and `scale_source`: `recorded` when they are the scan size the bundle
  records, `entered` when the user gave another one or one the bundle does not
  record (`MeasureResult.scale_source`). A scale entered for a bundle without a
  scan size was otherwise recorded nowhere but GUI04's log. Earlier CSVs still
  read. No measured value changes, but the CSV written for the same bundle is
  no longer byte-identical.
- GUI01 opens its results in the other tools. 「GUI02で開く」, 「GUI04で開く」
  and 「GUI06で開く」, above the preview, open the bundle the preview shows in
  Plot Profiler, Fiber Tracker or Bundle Editor. At the head of the file list,
  「GUI03で開く」 opens Fiber Morphology Statistics with every bundle directly
  inside the folder registered in its first group; the paths are handed over
  through a list file (`afm_nanofiber_analyzer.plugin_launch.path_list_arguments`), because a
  command line holds a limited number of characters. 「GUI05で開く」 beside it
  hands the folder to Thumbnail Viewer, which adds the bundles directly inside
  it. Each press opens a new window. The plugins are started
  through the launcher's `--run-plugin`, which now hands the arguments after
  the module name to the plugin as `sys.argv[1:]` (`afm_nanofiber_analyzer.plugin_launch`). The
  three preview buttons stand beside 「画像を保存」 and 「個別表示」; to make room on
  that row, the preview's four font sizes are set in a window opened by
  「フォントサイズ…」. Analysis results do not change.
- GUI05, Thumbnail Viewer (`guis/GUI05_Thumbnail_Viewer.py`), shows the
  `calibrated` height images of many `.b2z` bundles as a gallery of thumbnails
  and saves the gallery as A4 sheets. Bundles are added with 「フォルダを追加」
  (the bundles directly inside a folder), with 「ファイルを追加」, or by dropping
  files and folders onto the gallery; a bundle already listed is skipped, and
  an unreadable one is listed below the pages with the reason. The gallery is
  drawn as the pages of the sheet, so the orientation, 「列数」 and 「行数」
  arrange the screen as they arrange the saved sheet, and 「表示」 draws the
  pages fitted to the gallery or at a percentage of the paper size, which Ctrl
  with the mouse wheel changes. Bundles appear in the order they were added
  and are rearranged by dragging; the 「並べ替え」 menu sorts the gallery by
  name or by date once. Each thumbnail is drawn under its file name with the
  physical aspect ratio of its scan. A scale bar and a color bar under each
  image state its size and the height range its colors span, because every
  image is colored over its own automatic range
  (`ui_tools.compute_auto_vrange`); entering vmin / vmax changes the range of
  the selected images, of all of them after Ctrl+A. Both bars are shown from
  the start, 「スケールバー」 and 「カラーバー」 turn them off, and
  「フォントサイズ…」 sets the text sizes of the sheet.
  「GUI02で開く」 and 「GUI04で開く」 open the selected bundles in Plot Profiler
  and Fiber Tracker, and 「GUI03で開く」 opens one Fiber Morphology Statistics
  window with every selected bundle registered in one group. 「シートを保存」 writes the pages, either all in a single
  PDF or as a PNG per page (`_p01`, `_p02`, … when there are several), reading
  the images again from the bundles. There is no print command: the saved
  sheet is printed from the application that opens it. Dropping files uses the
  new dependency `tkinterdnd2`; when it cannot be loaded the window opens
  without drag and drop. Dropping was checked on
  Windows only. Analysis results do not change.
- GUI03 shows the calibrated height image of the selected bundle under the
  list of registered files, colored over the automatic range of
  `ui_tools.compute_auto_vrange` and read by `ui_tools.read_height_image`, the
  reader GUI05's thumbnails now use too, so a scan that should not be
  aggregated can be recognized before it is measured.
- GUI03 moves registered files between groups. Dragging file rows onto another
  group, or 「グループへ移動」 in the right-click menu, moves them there, several
  rows at once when they are selected with Shift or Ctrl. A file the target
  group already holds is not moved, every move is logged, and when the list
  changes after a result was produced, a note beside the run button and in the
  statistics window says that the histogram has to be created again.
- GUI06, Bundle Editor (`guis/GUI06_Bundle_Editor.py`), corrects the results
  of an analysis by hand. It opens one `.b2z` bundle written by GUI01 and
  draws the result of every stage as layers over one another: the kinks, the
  centerlines, the skeletonized image, the binarized image, the ridge mask
  (the fiber mask the background calibration excludes from its fill), the
  background-corrected image and the original data, the height images in the
  `afmhot` colors. Each layer has a checkbox, an opacity slider and a place in
  the stack that dragging changes, and an overview of the background-corrected
  image frames the part in view and moves the view when the frame is dragged.
  「表示移動」 and 「ズーム」 move and zoom the view, and with the Space key held a
  left drag moves the view whatever tool is chosen. 「鉛筆」 and 「消しゴム」
  edit the ridge mask and the binarized image, and the skeletonized image takes
  「消しゴム」 alone. Their brush is placed on the pixel grid, as GIMP's pencil
  is, its outline shows the pixels a click paints, and the `[` and `]` keys
  change its size. After 「キンク：」, 「追加」, 「消去」 and 「移動」 place
  kinks on the skeleton pixels of a traced fiber, and 「編集」 sets the angle of
  a kink by two end points dragged along the skeleton: the angle is the one
  between two arms, each running from the centerline point half an apparent
  width from the kink to its end point. A kink the analysis found keeps the
  stored angle until an end point is moved. The buttons after 「再実行」 run one
  stage again on the results as they stand (ridge mask detection, background
  correction, binarization, skeletonization, kink detection). Those of the
  first three open the parameters of their stage first, with 「設定の保存」,
  「設定の読み込み」 and 「解析時の値に戻す」, and the last two ask every time. A
  result is marked 「古い」 when something it is computed from has changed
  since. 「元に戻す」 and 「やり直す」 cover every change, and their tooltips name
  the change each acts on next. 「名前を付けて保存…」 (Ctrl+Shift+S) writes a bundle and its
  `_param.json` under another name, by default with `_edited` appended; a
  bundle written by the analysis is never overwritten. 「上書き保存」 (Ctrl+S)
  writes the edits over the opened bundle after a confirmation, only when that
  bundle is an edited one and something has changed since it was opened or
  saved; while a bundle written by the analysis is edited, Ctrl+S opens
  「名前を付けて保存…」 instead. The original data comes from the bundle's `original`
  key or from the input file in the bundle's folder, which is checked against
  the recorded SHA-256 digest; without it the ridge mask cannot be detected
  again and the background correction cannot be run again. Only a bundle of
  the current format can be edited. Analysis results do not change.
- A bundle saved by GUI06 records the edit without a new format version, in
  three additions: the metadata entry `manual_edit` (one record per save: the
  results changed by hand, the results that were not computed again after
  something they are computed from changed, the stages run again, the bundle
  the edit started from, the time, the release and, when entered, the name of
  the editor), the metadata entry `kink_arms` (the kinks whose angle was set
  by end points; for these `ka` is the angle between the arms and `ke` is π
  minus it) and the array key `fiber_mask` (the ridge mask). GUI02 to GUI05
  and `cli.py` read such a bundle as they read any other and do not mark it
  as edited. GUI03 and GUI04 judge the kinks again by the kink rule on a
  fibril reconnected from fragments and on a sub-fiber cut out by the height
  filter, so a kink placed by hand on such a fiber is not carried over.
- `BGCalibrator.calibrate_with_mask` repeats the background calibration with a
  given fiber mask in place of the detected one, for the `trendfill` and
  `spline1d` methods. GUI06 uses it to apply a ridge mask corrected by hand,
  and `afm_nanofiber_analyzer/bundle_edit.py` holds the part of the editor
  that does not depend on the GUI. Analysis results do not change.
- The data of GUI04's height profile plot can be saved as CSV, one row per
  point along a fiber with its length along the centerline (`length_nm`), its
  height (`height_nm`), whether the height statistics use it
  (`used_in_stats`) and whether it is a kink (`kink`): from the detail window
  for the fiber shown ("CSVで保存"), from the fiber table for the selected
  fibers or every fiber ("プロファイルCSV"), and for many bundles at once with
  `cli.py profiles`, whose `--curated` applies the exclusions and connections
  saved in GUI04 (`measure.write_profiles_csv`,
  `measure.collect_measure_results`). Analysis results do not change.

### Changed

- The analysis package `lib` is renamed `afm_nanofiber_analyzer`, so it can be
  installed with `pip install` and imported from Python code outside the
  checkout, such as a Jupyter notebook
  (`from afm_nanofiber_analyzer import bg_calibrator`). **Code that imports
  `lib` must import `afm_nanofiber_analyzer` instead**; no alias keeps the old
  name working. `pip install` installs only this package: the launcher, the GUIs
  and the CLI are not installed and run from the checkout (`python Main.py`,
  `python cli.py`). No analysis result changes.
- GUI03 keeps each bundle's traced fibers between runs, so changing the
  quantity, the aggregation unit or the frame mode no longer traces every bundle
  again; a bundle is measured again when it, its exclusion or connection
  sidecar, or a setting the measurement depends on has changed.
  `measure.collect_fiber_stats` and `measure.collect_fiber_curvature` take the
  mapping as `cache`. No measured value changes.
- Units of the input are read instead of assumed. A `.gwy` with no channel in a
  length unit, including one whose channels record no unit, is refused by GUI01
  and `cli.py process` unless `--channel` names one: the automatic choice fell
  back to a phase or other channel and stored its values as nanometres. A text input whose header declares a value unit that is
  not a length (Gwyddion `# Value units`, Shimadzu `[DATA Unit(...)]`, or a
  single-column label such as Bruker's `Height(nm)`) is refused by every loader,
  GUI02 included, and a declared length unit is converted; Shimadzu's and
  Bruker's declarations were not read before. A `.gwy` scan size is read in the
  channel's lateral unit rather than assumed to be metres. Length units are read
  in any case as metres, millimetres, micrometres (also `um` and `micron`),
  nanometres, picometres and angstroms, as symbols or spelled out; no other
  prefix is read, so `MM` is a millimetre. Inputs in nanometres, and
  Gwyddion inputs in metres, give the same results as before; a file declared in
  another length unit is measured in that unit from this version.
- GUI03 takes Mann-Whitney U as the primary between-group test, Holm-corrected
  across all pairs, and shows the KS p-value uncorrected as a reference (`KS p
  (reference)`): both tests were shown corrected side by side, and reading
  whichever came out smaller tests each pair twice. The comparison CSV is
  unchanged and still holds the corrected KS value.
- GUI03 warns when the compared bundles were analyzed on different
  centerlines, for any quantity, because every measurement reads the line, and
  when the bundles compared for `kink density` were judged at different kink
  thresholds, which are different definitions of a kink; the between-group test
  still runs; such bundles are compared on one rule after being analyzed again
  at one threshold. The results table and the statistics CSV (a new last column, `median W (nm)`)
  show each group's median apparent width, the scale its kinks were judged at.
  The log gives each group's median pixel noise and warns when the bundles differ
  in pixel size or format or when a bundle's fibers stand below the noise limit
  of the analysis warning.
- GUI03 says under the comparison table that the correction covers one quantity
  at a time and, under `include` and `exclude`, that a length comparison also
  holds a difference in frame bias, because the frame shortens long fibers more
  even at one scan size.
- The kink rule searches for candidate bends down to a fixed excess turning of
  10° instead of at the threshold, and a maximum of the window turning is shut
  out only by a curvature-maximum candidate at least as strong; the **bundle
  format is now 1.6**. **Kinks found with the default settings change from this
  version**: compared on the same traced lines of the three bundled scans, 162
  of 220 fibers kept the same kinks; on the others, of the 116 kinks found by
  both rules 84 moved by at most a quarter of an apparent width and the rest by
  at most 0.73 widths, 4 kinks were added and 3 lost. Scored against the visual
  reference, 49 of the 53 clear kinks were found and 1 was displaced, against
  50 found before, with 64 unmatched detections either way. A bundle of
  format 1.5 or older is measured as stored.
- Bundles no longer store the bends below the kink threshold: the keys `wp`,
  `wa` and `we` and the vlmeta entry `weak_bend_floor_deg`, which formats 1.6
  and 1.7 wrote, are not written, and the **bundle format is now 1.8**. GUI03's
  kink-threshold field, `cli.py measure --kink-threshold-deg` and
  `measure_bundle(kink_threshold_deg=...)`, which applied another threshold to
  those bends, are removed; bundles analyzed at different `kinkangle_deg` are
  compared after being analyzed again at one threshold, and GUI03 warns when
  they differ. A bundle of format 1.6 or 1.7 is read as before, with those keys
  ignored. Kinks and every measured value are unchanged.
- GUI03 offers `kink density` per `image` only: the total kink count of a
  scan over the total judged length of its fibers, tested between groups with
  the scan as the replicate. One fiber's density takes the values 0, 1/L,
  2/L... of its judged length L, so a per-fiber distribution is shaped by the
  fragment lengths: a fragment judged over a few nanometres read a very large
  density from a single kink, and on the three bundled scans (the NDTOC scan,
  which records no scan size, taken as 2 µm) the unweighted per-fiber mean was
  3.74, 3.28 and 7.59 kinks per µm against pooled kinks over pooled judged length
  of 2.08, 2.06 and 5.11. **GUI03 no longer has a `fiber` unit for kink
  density.** Per-fiber densities in GUI04 and the CSV do not change.
- The measurement regression test (`tests/test_measurement_regression.py`) now
  also fingerprints each fiber's mean curvature, which GUI03 and GUI04 show but
  the per-fiber CSV does not contain, so a change to curvature alone no longer
  passes unnoticed. Its baseline gained the curvature fingerprints and lost the
  entries of the two cropped samples, which no test compared; the recorded
  fiber counts, lengths, CSV and height fingerprints are unchanged, so
  **analysis results do not change**.
- GUI03 no longer compares `kink angle`, at any unit. The angles are those of
  the bends the kink threshold selects, so their distribution is cut at the
  threshold, and what the angle of a kink reflects has not been established.
  GUI04 shows each fiber's kinks and the fiber CSV exports every kink angle.

- Bundle format **1.2**: the vlmeta entry `centerline` records the line a
  bundle was analyzed on, and every reader builds the fibers on exactly that
  line. No array changes, but 2.0.x reads every bundle as judged on the
  half-maximum line, so it refuses a 1.2 bundle rather than drawing kinks on
  a line they were not judged on. Bundles of format 1.1 and 1.0 read as
  before.
- Bundle format **1.3**: the centerline, the apparent width and the kink rule
  work in the scan's physical geometry, with Y scaled by the pixel aspect
  (`afm_nanofiber_analyzer.bundle_schema.pixel_aspect`) taken from the recorded scan size. On a
  scan whose X and Y pixel sizes differ they worked in pixel geometry, so kink
  angles and widths were those of the pixel grid rather than of the specimen:
  a 120° corner on pixels half as tall as they are wide read as 109°. **Kink
  angles, kink counts, widths and the centerline change from this version for
  scans with non-square pixels**; scans with square pixels, or with no
  recorded scan size, are unchanged. A 1.2 or older bundle was computed in
  pixel geometry and is still read in it, so its line and its stored kinks
  agree; re-analyze it to obtain the physical geometry.
- GUI03 is renamed from Fiber Height Histogram to **Fiber Morphology
  Statistics**, and its file from `guis/GUI03_Fiber_Height_Histogram.py` to
  `guis/GUI03_Fiber_Morphology_Statistics.py`; a shortcut or script that runs
  `Main.py --run-plugin guis.GUI03_Fiber_Height_Histogram` must use the new
  module name. It has measured six quantities with three plot types, for one
  group as well as between groups, so the old name described only part of it.
  The quantity, aggregation-unit and plot-type selectors move to the input row
  and the "apply exclusions/connection" switches to the row below it, so both
  rows fit the default window in every UI language; the "1 sample = …" hint,
  which that row could not display at the default width, is removed (the
  aggregation-unit tooltip and the result caption say the same). The
  figure-size fields, which were labelled as orientations
  ("Landscape"/"Portrait" in the English UI), are now the figure's width and
  height in inches. Results do not change.
- `BGCalibrator` built directly in a script now defaults to
  `spline1d_axis='x'`, the same as `ProcParams`; it defaulted to `'y'`.
  **A script that constructs `BGCalibrator` with `bg_method='spline1d'` and no
  `spline1d_axis` gets different backgrounds from this version.** GUI01 and
  `cli.py process` analyse through `ProcParams`, which already used `'x'`, so
  their results do not change. On every test input, `'y'` left the per-row spread of
  the background larger than `trendfill` did, and on the higher-plant scan
  only `'x'` removed its scan-line glitch (`docs/validation.md` §1.6). The
  docstrings, and GUI01's descriptions of `spline1d` and `spline1d_axis` in
  the settings dialog, that said `'y'` removes horizontal stripes and `'x'`
  vertical ones (or that the axis selects the stripe direction) are corrected,
  and GUI01 lists
  `'x'` first in that drop-down. The
  internal helper `BGCalibrator._spline1d_fill` defaults to `'x'` as well; its
  only caller always passes the axis, so this changes no result.
- GUI01 no longer logs, after each file, what the pixel-unit settings amounted
  to in nanometres ("画素単位の設定の実効値 …"), and new bundles no longer carry
  the optional vlmeta entry `pixel_lengths_nm`. The bundle already records
  `params` and `spatial_calibration`, from which those values follow, and
  nothing read the entry. `PipelineResult.pixel_lengths_nm` is now always
  `None`. Bundles written by 2.0.x that carry the entry still load; the entry
  is ignored. The bundle format version is unchanged, and analysis results do
  not change.
- `Skeletonizer.prune_branches` and `Skeletonizer.calc_branches_image` no
  longer take a `calibrated_image` argument, which neither read: the
  branch-point heights are classified beforehand by `set_low_bp_coor`. A
  script calling either method must drop that first argument. Analysis
  results do not change.
- The published API reference is English only: the Japanese lines of the
  bilingual docstrings are left out when Sphinx builds it (`docs/conf.py`).
  The docstrings in the source, and so IDE hovers and `help()`, keep both
  languages.
- GUI02 warns when an opened file records no scan size (a `.npy` file, a text
  export without a size header, or a bundle written before the scan size was
  recorded) and names the scale it keeps. That scale, set by the previous file
  or the default, otherwise carried over silently into the profile distances.

- Bundle format **1.4**: the apparent width W, which every length of the
  centerline placement and the kink rule is a multiple of, is read at the
  level halfway between each cross-section's base and the first maximum
  uphill from the track point, the fiber's own crest, instead of halfway to
  the cross-section's overall maximum. A taller fiber within the ±12 px
  searched raised the level of a faint fiber beside it toward the faint
  fiber's own crest, and above it when the taller fiber was about twice as
  high or more, so the faint fiber was measured too narrow, or zero wide, and
  zero widths were counted in the median. A skeleton point below its own half maximum is no longer
  counted. Two limits remain: a faint fiber that is only a shoulder on a
  taller fiber's flank still climbs to the taller fiber's crest, and a taller
  fiber so close that the profile between them stays above the faint fiber's
  half maximum widens the measured width across both. **Widths, centerlines, kinks, lengths and heights change from this
  version** for the fibers whose width changes: on the five bundled
  scans W changed for 51 of 221 fibers (14 of 60 on the tunicate scan, 35 of
  139 on the Bruker scan, 2 of 15 on the higher-plant scan, none on the
  synthetic scans), and the kinks stored fell from 161 to 156, on five
  fibers. Against the visual kink reference the clear kinks found stay at 58
  of 64, and the reported bends that match no marked kink fall from 65 to 60. A reader places the line of a bundle of format 1.1 to 1.3 with the
  width definition its kinks were judged with.
- The kink density of a connected fibril leaves its bridges out of the length
  it divides by, because no fiber was observed there; with bridge kinks not
  judged, also every position whose window reaches a bridge. **Kink densities
  of connected fibrils change from this version**; fibers without a bridge are
  unchanged.
- The connection search, GUI04's connection candidates and the candidate test
  of GUI04's 「非孤立を除外」 compare distances and angles in specimen geometry,
  with the row scaled by the pixel aspect, as the centerline and the kink rule
  do. Nothing changes for square pixels or for a stored connection, which is
  not searched again.
- Each cross-section the centerline is placed on, and the apparent width W is
  read from, is sampled symmetrically about the track point, and where it rises
  on both sides of that point the climb to the fiber's crest goes to the nearer
  crest, and to the higher one at equal distance, instead of always toward the
  same side of the normal (`centerline._climb_to_maximum`). Tracing a fiber the
  other way reverses its normals, so the one-sided climb moved the centerline,
  and every curvature and kink read from it, with the direction the fiber
  happened to be traced in. The **bundle format is now 1.7**; a bundle of
  format 1.6 or older is still placed with the one-sided climb it was judged
  with (`bundle_schema.symmetric_section_from_meta`). **Centerlines and kinks
  found with the default settings change from this version**: on the three
  bundled scans the stored kinks went from 7, 70 and 63 to 7, 69 and 63.
- GUI03's `Kaplan-Meier` estimate is made once per group, over all the
  group's bundles. The log and the statistics CSV give each quartile's 95 %
  interval from resampling the fibers 200 times, with a fixed seed, and the
  statistics CSV gains twelve last columns: the range each quartile lies in
  when the estimate does not reach it, and the intervals.
- GUI04 opens one `.b2z` file, with 「📂 ファイルを開く」 or from GUI01's
  「GUI04で開く」, instead of listing a folder: the file list on the left and
  「📂 フォルダ選択」 are gone, and the window title names the open bundle.
  Opening the bundle already open reads it again from disk. Because GUI01 can
  open one bundle in two windows, saving the curation asks before overwriting
  an exclusion or connection file that changed on disk after the window read
  it. Analysis results do not change.
- GUI03 registers `.b2z` bundles file by file, with 「ファイル追加」 (several at
  once), instead of by folder, and lists them under their group. A group stands
  for one specimen, and its bundles are aggregated together. 「フォルダ追加」 is
  gone; selecting every file in the dialog registers a folder's bundles. A
  registered file that is no longer on the disk is named in the notices of the
  run, and the lines the log gave per folder are given per group.
- GUI03 shows the statistics table and the between-group comparison in a
  window of their own, opened with 「統計処理」 beside 「数値を保存」.
  「統計値を保存」 and 「比較を保存」 are in that window. Closing it hides it, and
  a run made while it is open refreshes it.
- Measuring a bundle traces each skeleton component inside its bounding box,
  grown by one pixel, instead of over the whole image
  (`fiber_tracking_image._build_fiber`). `imp_tools.tracking` searches every
  pixel of the array it is given for the two endpoints, so the whole image was
  searched once per component. GUI03, GUI04 and `cli.py measure` / `heights`
  all build their fibers this way. On the three bundled scans, analyzed with
  the default settings, the 220 fibers built are identical in every field, and
  building them took 5.1 s instead of 9.8 s. No measured quantity changes.
- The bundled test data are in one folder, `testdata/`, instead of one folder
  per specimen and format. The Gwyddion text exports of the higher-plant scan
  are renamed `_20250318-164122_T.ssp_gwyddion_ja.txt` and
  `_20250318-164122_T.ssp_gwyddion_en.txt` (Japanese and English headers), so
  their bundles no longer take the name of the `.gwy` file's bundle, and the
  scale tables are merged into `testdata/scale_table_sample.csv`. The
  regression goldens are keyed by the new paths; their values are unchanged,
  so no analysis result changes.
- In Plot Profiler (GUI02), the button that returns the height map to the
  whole image is renamed from 「リセット」 to 「全体表示」 and sits right of the
  zoom tool, before the coordinate readout. The guide shown before a profile
  is drawn no longer says that a left click pans, which it does only with the
  pan tool selected, and shows the right click that places a point in large
  bold type. The same button of Fiber Tracker (GUI04) is renamed 「全体表示」
  too, and keeps its place.
- Fiber Tracker (GUI04) asks before opening a bundle whose saved exclusions and
  connections (`<stem>_excluded.json`, `<stem>_connect.json`) were recorded
  against a skeleton the bundle no longer holds, as after a re-analysis in
  GUI01. 「はい」 opens it with nothing connected or excluded and leaves both
  files on disk; 「除外・連結を保存」 is then enabled and replaces them with what
  the window shows. Until now such a bundle failed to load with an error asking
  to connect it again, so the files had to be deleted by hand. Curation saved
  with 2.0.1 meets this check once its bundle is re-analyzed with this version
  and the skeleton changes. Analysis results do not change.

### Fixed

- A fiber's height statistics no longer give back the samples within one width
  of a cut end or of a bridge when fewer than three would remain
  (`measure.height_sample_mask`); those samples read the other fiber's skirt at
  the crossing. A fragment that lies wholly within these zones keeps no sample,
  and its `median (nm)`, `max (nm)` and `p90 (nm)` are blank in GUI04's table
  and the fiber CSV, NaN in `FiberStats`, and it contributes no `height` per
  `fiber` to GUI03; a fiber with no height sample at all also reads NaN instead
  of 0.0. On the three bundled scans at the default settings, 16 of the 142
  fibers of the Bruker scan changed, 15 of them (10.2–26.4 nm long) now without
  a height; the other two scans did not change. **Per-fiber heights change from
  this version.**
- The Plot Profiler (GUI02) reads each profile sample from the pixel that
  contains it (`order=0`) instead of interpolating bilinearly between pixels, so
  a crest crossed between pixel centres no longer reads below its highest pixel:
  by up to 20 % on a synthetic ridge with a Gaussian width of one pixel, and by a
  median of 0.3–1.2 % on fibers of the bundled scans at line width 1. The
  samples of a wide sampling band that lie beyond the image edge are left out
  of the aggregation instead of reading the edge pixel again, which weighted it
  in the mean (by up to 1.03 nm on lines along the edges of the bundled scans at
  line width 5). It also
  clears the previous channel's points and profile after a `.gwy` channel
  switch, takes the extent of a channel whose extent differs, keeps the image on
  screen measured with its own scale and named as itself when another file fails
  to load, refuses a `.gwy` whose automatically selected channel has no length
  unit (including one that records no unit), as GUI01 and `cli.py process` do,
  ignores right-clicks off the image and on the colorbar, and accepts only an
  odd line width of 1 or more, so one sample lies on the line (an even width put
  the samples half a pixel off the line on either side and none on it).
  **GUI02 profile heights change from this version.**
- GUI03 refuses to aggregate a group that holds two analyses of the same scan
  lines of one input file, and lists the pairs. GUI01 keeps a scan's
  whole-image bundle when the scan is later analyzed as scan-line ranges, so
  both can be registered in one group, as can a copy of a bundle under another
  name; pooled, every fiber of the overlap was counted twice, and on the NDTOC scan
  with its rows 0–512 beside it, 116 fibers read as 190 from two images. The
  input file is the bundle's recorded `input_sha256`, or the file name less its
  `_r<start>-<stop>` suffix for a bundle without one, and
  the log says when only names were compared. Ranges that do not overlap are
  aggregated as before. **GUI03 no longer aggregates such a group.**
- GUI03's histogram ends at the entered maximum. Its bin edges stopped one step
  short of it, so the last bin was not drawn and its samples were logged as
  outside the range and left out of `N in range` in the statistics CSV: with
  the default height range on the tunicate scan, 24.5 % of the skeleton-pixel
  heights were reported outside 0–10 nm, where 22.4 % lie. A range that is not
  a whole number of steps now ends its last bin past the maximum. **GUI03
  histograms, the share logged outside them and `N in range` change from this
  version**; the summary statistics and the tests do not.
- GUI03's curvature-window tooltip no longer says that a window that is too
  small returns a constant value whatever the true curvature (19.4 rad/µm at
  20 nm). Direction is quantised only on the lines that follow the skeleton
  pixels (`skeleton`, `skeleton_pixels`), which the tooltip now names: on arcs
  of 150–1200 nm radius digitised at 4.88 nm pixels, such a line read
  20.2–23.6 rad/µm at 20 nm, while the same arcs sampled off the pixel grid
  read 1/R.
- Ridge recovery (`ridge_recovery`, off by default) measures a candidate's
  length along the longest path through its skeleton, thinned with
  `skimage.morphology.thin` as the binarized mask is, with the corner-count
  weights of Vossepoel and Smeulders (1982)
  (`segmenter._skeleton_path_length_px`), instead of counting the pixels of its
  whole skeleton. The pixel count read a diagonal segment about 1.4 times short,
  so of two ridges of one length the one along a row could be kept and the
  diagonal one dropped; and it counted the side branches that thinning grows
  near the ends of a wide recovered region, whose number changes with the
  ridge's direction. **Analyses with ridge recovery on change from this
  version**; the default analysis does not.
- `trendfill` and `spline1d` no longer subtract narrow fibers that run along a
  scan axis as background. Their fiber mask accepted a sharp ridge without a
  flat crest only when it spanned more than `noise_detect_factor` (10) pixels
  along the scan line, and a fiber narrower than that, crossed at right angles
  by the lines of the other axis, never did when its crest fell on a pixel
  centre. On synthetic fibers of apparent width 3.2–4.7 px, between 83 and 98 %
  of the height was subtracted at 0–3° to the scan lines, and up to 16 % at 45°
  and 90°, depending on where the axis lay on the pixel grid, and of six such
  fibers inspected at 0° and 3°, the skeleton followed four for less than half
  their length. Such a short mark is now kept when it
  lines up with the other marks of its scan direction into an object longer
  than `noise_detect_factor` (`BGCalibrator._lined_up_marks`), so the
  mask covers these fibers at every angle and position (`docs/validation.md`
  §1.12). The same search also skipped a sharp ridge followed by only one more
  run on its scan line; it is now examined. On the bundled scans, the four
  bright patches on the scan-line glitch of the higher-plant scan are no longer
  traced as fibers, and the background between two converging fibers at the
  right edge of the tunicate scan is no longer overestimated. **Calibrated
  heights, masks, skeletons and measurements change from this version**
  wherever such a fiber or ridge occurs.
- The curvature of a connected fibril no longer includes the corners of the
  connector's bridges: a point whose window reaches a bridge is left out
  (`measure.fiber_curvature_profile`). A bridge is a straight segment drawn
  across a gap where no fiber was observed, so the turning at its ends came from
  the connection. With the fragments auto-connected at the default settings on
  the three bundled scans, the bridges had raised a connected fibril's mean
  curvature by a median of 10 %, 1 % and 5 % (at most 22 %, 148 % and
  1114 %), and 4 of the 34 connected fibrils of the Bruker scan now have no
  curvature, because every window reaches a bridge. **The curvature of
  connected fibrils changes from this version**; fibers without a bridge are
  unaffected. The straightness of a connected fibril still runs over the
  bridges, which can only raise it (`docs/gui04_measurements.md` §3.5).
- The synthetic scans the evaluation in `docs/validation.md` §4 is measured
  on now sample the probe-dilated fiber at each pixel centre, as a scan does
  (`tests/synthetic_fibers.py`: `render_scan`, and the new `dilate_analytic`
  for the twisted ribbons). They dilated a pixel-sampled fiber instead, which
  lost most of a fiber narrower than a pixel between the pixel centres and left
  a crest that rose and fell along the fiber: at the coarsest pixel size of the
  kink sweep (5.2 nm) the crest of a 3 nm fiber read between 1.15 and 2.85 nm.
  The numbers of `docs/validation.md` §4.2–§4.9 that come from these scans are
  measured again. Two statements there change: at the coarsest pixel size of
  the sweep most corners are now found, and the arm that looked broken at the
  heaviest noise is intact in the raw scan and is removed by background
  calibration. **Analysis results do not change.** The negative-control test
  checks a 140° corner instead of a 145° one, whose 35° turn reads on either
  side of the 30° threshold depending on the noise seed.
- The linearity filter (`Segmenter._remove_nonlinear_objects`) no longer
  judges a component by how it lies on the pixel grid. It cropped each
  component without a margin, so Canny did not count the outline lying on the
  sides of the bounding box, and a straight band along the rows or columns
  scored 0 and was removed; it compared Hough votes, which count pixels, with
  `h_length`, so a diagonal line had to be up to √2 times longer than one
  along an axis; and it took a component's length from the sides of its
  bounding box, which are up to √2 times shorter than a diagonal component.
  The crop now has a one-pixel margin, a line's votes are read as a length at
  its own angle, and the length test uses the component's largest extent
  (`segmenter._max_extent_px`). `h_length`, `h_sratio` and the 1000 px
  exemption keep their values and meaning. Synthetic rods with round ends,
  40 and 60 px long and 3 to 9 px wide, were removed along the rows and the
  columns and kept at every other angle; they are now kept at every angle, as
  is every tested rod of 28 px or longer (24 px or longer at a width of 3 px),
  while shorter ones still depend on their angle (`docs/validation.md` §2.5).
  On the bundled scans the final binarized masks gained 11 components and lost
  none: on the tunicate scan two fiber pieces and one piece that cannot be told
  apart, on the Bruker scan three faint strands ending in particles and one
  particle, and on the higher-plant scan four patches on its disturbed scan
  line, which are traced as fibers unless that line is left out (GUI01's
  scan-line range, or an exclusion in GUI04). **Fiber counts and every
  measurement change from this version**: with the default settings 139 → 143
  fibers on the Bruker NDTOC scan, 15 → 19 on the higher-plant TOC scan and
  60 → 63 on the tunicate scan.
- The apparent width W is no longer read too narrow on fibers that span many
  pixels. Each cross-section was read over a fixed ±12 px, and its base is the
  section's 10th percentile, so on a fiber wider than about 10 px the base lay
  on the fiber's own skirt: a fiber 24 px wide read 14 px, and no fiber read
  wider than about 15 px. `centerline.measure_apparent_width` now reads the
  sections again over 2 W when the range is shorter than 1.25 W, and keeps
  that reading only when most of its sections hold a single crest, so a
  neighbouring fiber is not taken in. Every length of the kink rule is a
  multiple of W, so **apparent widths, kinks and the quantities measured
  along the centerline change from this version** on fibers wider than about
  10 px. On the bundled scans W changed on 17 of 60 fibers of the tunicate
  scan, 19 of 139 of the NDTOC scan and 4 of 7 of the artificial scans, and
  the kinks found fell from 69 to 67 on the tunicate scan and from 14 to 13 on
  the anisotropic artificial scan: a detection at a fiber junction and two
  duplicate detections on step-shaped bends. Against the visual kink reference
  one unmatched detection fewer remains (60 to 59); the clear kinks found are
  unchanged. This is bundle format **1.5**; a reader reads a bundle of format
  1.4 or older over the fixed range, as it was judged
  (`bundle_schema.width_range_adaptive_from_meta`).

- The difference histograms the `trendfill` and `spline1d` background methods
  fit their noise Gaussian to now span the median plus and minus 8 robust
  standard deviations of the differences (`BGCalibrator._noise_range`)
  instead of their full range. Over the full range the bin width was set by
  the largest step in the image rather than by the noise: on the five bundled
  scans the fitted noise width was 0.8 to 2.0 bin widths, so the thresholds
  taken from it depended on the most extreme pixel pair; it is now 7.5 to 10.7
  bin widths, and the fitted width moved by -13 % to +8 %. **Background-corrected
  heights, masks, skeletons and measurements change from this version** for
  those two methods. On the bundled higher-plant scan a fiber the binarization
  had missed is now detected (total contour length 3791 to 4064 nm); on the
  other scans the changes are local and small.
- With `apply_median` set, the 3x3 median filter now reaches only the image
  segmentation and skeletonization read (`ProcessedImage.detection_image`);
  the stored calibrated heights, and every height measured from them, are
  unfiltered. On a ridge running along a row or column the filter replaced the
  crest with the height one pixel to the side, which on synthetic ridges
  lowered the crest by 26.5 % at a 3 px full width at half maximum, 10.5 % at
  5 px and 1.9 % at 12 px, and by about half that on diagonal ridges.
  **Heights change from this version for analyses with `apply_median` on**;
  the default (off) is unchanged.
- Ridge recovery (`ridge_recovery`) now works on scans whose X and Y pixel
  sizes differ: the heights are resampled along Y onto square pixels before
  its isotropic Frangi filter runs, so one scale is one physical width in
  every direction and a skeleton's pixel count is a length. Taken as square,
  a 150 nm synthetic ridge running along Y on pixels twice as tall as they are
  wide was measured as 75 nm and dropped by the 100 nm length test.
  **Masks with ridge recovery switched on change from this version for scans
  with non-square pixels**; square pixels are unchanged.
- A fiber whose apparent width measures below 2 px is now scaled by 2 px
  (`centerline._MIN_WIDTH_PX`) instead of the 8 px fallback, which scaled its
  kink rule by several times its own width; the fallback is used only when no
  width could be measured. **Kinks of such narrow fibers change from this
  version**; no traced component of the bundled scans is that narrow, so
  their results are unchanged.
- Analyzing part of a scan's rows (GUI01's scan-line range, `cli.py process
  --rows`) no longer records a Y scan size that makes the pixels shorter in Y
  than in X. The scan size was scaled for a measurement that divides by the
  stored row count, while `afm_nanofiber_analyzer.measure` divides by that count plus one, so a
  crop's Y pixel size came out low by the factor N(k-1)/((N-1)k) for k kept rows
  out of N: on a 256-line scan, 0.7% for a 90-line crop and 2.7% for a 32-line
  one. The pixel size is now computed in one place,
  `afm_nanofiber_analyzer.bundle_schema.pixel_size_nm`, which the pipeline and `afm_nanofiber_analyzer.measure` both
  use. **Lengths, curvatures and kink densities of fibers in a cropped analysis
  change from this version**, and a cropped analysis now measures with the same
  pixel size as the whole image; bundles written by a cropped analysis must be
  re-analyzed to receive the corrected scan size. Ridge recovery
  (`ridge_recovery`) converted its nanometre settings with a pixel size divided
  by the stored column count, 1/(W-1) too large for a W-pixel-wide scan (0.4%
  at 256 px, 0.1% at 1024 px); **masks with ridge recovery switched on can change
  from this version**. Whole-image analyses with the default settings are
  unchanged.
- GUI02 measures a bundle's height profiles with the pixel size `afm_nanofiber_analyzer.measure`
  uses (`afm_nanofiber_analyzer.bundle_schema.pixel_size_nm`). It divided the recorded scan size by
  the stored pixel count, not that count plus one, so every distance along a
  bundle's profile was (N+1)/N times too long for N stored pixels on that axis,
  and the heatmap was drawn that much too wide. On the bundled tunicate and
  higher-plant scans, analyzed at 2 µm, a whole-image bundle's distances were
  0.1% long and a 40-line crop's Y distances 2.6% long. **Profile distances
  measured in GUI02 from a `.b2z` bundle change from this version**; text,
  CSV, `.npy` and `.gwy` inputs, which are not trimmed, are unchanged.
- The fiber mask of `trendfill` and `spline1d` now scans the last row of the X
  difference map and the last column of the Y difference map, which
  `BGCalibrator._extract_fiber` left unscanned. A fiber crossing the last row or
  column of the analysis image went unmarked there, so the background under it
  was raised and its calibrated height near that edge came out low (by up to
  0.8 nm on the Bruker test scan, where the skeleton also gained a small loop at
  the edge). **Background-corrected heights, and the masks, skeletons and
  measurements built on them, change near the last row and column from this
  version**; elsewhere results are unchanged.
- A fiber's centerline no longer extends past the edge of the scan. At a fiber
  that runs off the scan, the last points could be placed up to 1.6 px beyond
  the outermost pixel centre, where no height was measured: they added contour
  length and widened GUI04's individual view past the image. Every point is
  now kept on the image. **Kink results change from this version** for fibers
  that reach the scan edge: moving an end shifts the arc-length sampling the
  kink rule reads along the whole fiber, so bends at the threshold can be
  judged differently. On the bundled scans one clear kink of the visual
  reference that was previously merged with its neighbour is now found (60 of
  64 against 58), false detections are unchanged, and lengths change only at
  such fibers' ends.
- GUI04's manual-connection dialog lists each partner fiber once. It listed
  every pair of ends, so a short partner appeared up to four times with
  different distances and angles; the row kept is the pair that sorts first
  (automatic gates, then distance), which is the pair that is joined.
  `connection_candidates` and `connection_candidates_by_index` return one
  entry per partner accordingly. No measured quantity changes.
- GUI04's "連結を解除…" opens a list of every junction in the image, so one
  wrong join inside a fibril can be cut without taking the whole fibril apart,
  and every connection can be removed at once (`plan_without_junctions` in
  `afm_nanofiber_analyzer.connect_selection`). The undo button is renamed from "連結を取消" to
  "元に戻す" and the log names the operation it took back: beside "連結を解除"
  the old name read as a second way to disconnect, so undoing a disconnection,
  which joins the fibril again, looked like the opposite of what was asked.
- Measuring a bundle no longer cleans its skeleton a second time.
  `FiberTrackingImage` ran loop collapsing and spur pruning again, at their
  default sizes, on every stored skeleton before tracing it, so GUI03, GUI04
  and `cli.py measure` / `heights` measured a skeleton other than the stored
  one: a `max_loop_area` or `spur_length` set below its default (0 disables
  each) was in effect raised back to the default, and fibers could run along
  pixels the stored skeleton does not contain. With `max_loop_area` = 0, the
  two fibers enclosing the narrow gap on the tunicate scan
  (`docs/validation.md` §3.3) were still joined down the gap when measured.
  The skeleton is now traced as stored, as it already was for terminal-hook
  trimming. **Measured fibers change from this version** for:
  - bundles analysed with `max_loop_area` or `spur_length` below its default.
    With `max_loop_area` = 0, the higher-plant, tunicate and Bruker test scans
    now trace 14, 63 and 148 fibers instead of 12, 60 and 138;
  - bundles analysed before the next entry whose stored skeleton keeps a spur
    that terminal-hook trimming shortened to `spur_length` or less after spur
    pruning had run. The fiber it branches from is now cut at the branch
    point the bundle records: of the five bundled scans analysed with the
    default settings before that change, only the Bruker test scan changes
    (140 fibers instead of 138). Re-analysing removes the spur;
  - bundles of format 1.0. Those written by 1.0.0 were skeletonized without
    loop collapsing and spur pruning, so their fibers are now split wherever a
    loop or a spur leaves a branch point, as in 1.0.0. GUI03, GUI04 and
    `cli.py measure` / `heights` ask for such a bundle to be re-analyzed.
- Skeletonization prunes short spurs again after trimming terminal hooks.
  Spur pruning ran before hook trimming, so an arm longer than `spur_length`
  whose hooked tip was then trimmed could be stored as a spur no longer than
  `spur_length`, with a branch point that splits the fiber it grows from.
  **Analysis results change from this version** wherever that happened. Of the
  five bundled scans analysed with the default settings, only the Bruker test
  scan changes: one 11-pixel spur is no longer stored, the fiber it grew from
  is traced as one piece (138 fibers instead of 140), and one more kink is
  stored on it (63 instead of 62), at a bend the visual kink reference does
  not mark.
- GUI01's separate preview window of one analyzed file labels the colorbar of the original and calibrated
  height images "(nm)"; it read "(µm)", although the heights are in
  nanometres. Results do not change.
- GUI09 overlays are centered on their pixels too. The annotator was built on
  GUI04 and inherited the same upper-left placement, so the fiber track, the
  kink markers on both the overview and the single-fiber view, the filtered and
  color-coded fiber scatters, and the connection lines were all drawn half a
  pixel up and to the left. The connection lines are only shifted where they
  are drawn: the endpoint coordinates recorded in a connection label file stay
  integer pixel indices, so existing label files still match. Fiber bounding
  boxes are unchanged — a box edge belongs at the pixel boundary, not its
  center.

- The documentation said that an interpolated stretch of the centerline is
  straight, so that no kink or curvature can be found on it. Only the offset
  is interpolated; the point lies on the skeleton track smoothed over W/4,
  which keeps the skeleton's bends, so a kink or curvature found there has the
  shape of the skeleton. The algorithm and GUI04 documents, the `reliable`
  column's help and the docstrings now say so. Results do not change.
- GUI04's help for the `W (nm)` column and the GUI04 document said W is exact
  only for a fiber running along Y on a scan with different X and Y pixel
  sizes; that holds only for bundles of format 1.2 or older, which were
  measured in pixel geometry. Results do not change.
- GUI03's `image` kink density is the scan's total kink count divided by the
  total judged length of its fibers (`afm_nanofiber_analyzer.measure.fiber_judged_length_um`, the
  divisor of `fiber_kink_density`). It was the median of the per-fiber
  densities, which is 0 whenever more than half of a scan's fibers carry no
  kink, however many kinks the others carry. **GUI03's `image` kink densities
  change from this version.**
- GUI03's standard deviation of an unweighted sample divides by n − 1 (the
  sample standard deviation) instead of by n, and is left blank for a single
  sample instead of reading 0. Weighted samples (`Miles-Lantuejoul` per fiber)
  still divide by the total weight. The results
  table heading says which (`SD (n-1)` or `weighted SD`), and the statistics
  CSV gains a `std definition` column after the existing ones. **Standard
  deviations of unweighted samples reported by GUI03 change from this version**
  by a factor of sqrt(n / (n − 1)); no other statistic changes.
- The docstrings of `afm_nanofiber_analyzer.group_compare` stated that testing four groups pairwise
  without correction finds a false difference "about a quarter of the time",
  a figure that assumes the six tests are independent; they now say only that
  the rate exceeds the nominal 5%. They also now note that the KS p-value is
  conservative on tied samples. Results do not change.
- GUI03's between-group tests compute both p-values of a pair whose values can
  be split between the two groups in at most 100,000 ways by counting every
  split, which is exact when values are tied. With tied values scipy's
  Mann-Whitney U turned to its normal approximation, which gave three equal
  values against three other equal values p = 0.047, below the 0.10 that the
  note under the comparison table names as the smallest a pair of three can
  reach, and scipy's KS test treated the values as untied. **Mann-Whitney U and
  KS p-values of such pairs with tied values change from this version**, as do
  untied Mann-Whitney U p-values of such pairs in which both groups hold more
  than eight values, which scipy computed by its normal approximation; untied
  p-values that scipy computed exactly do not change. A larger pair with tied
  values and at most 5,000 values is tested on 20,000 random splits with a fixed
  seed, so **its p-values change from this version too**, and they cannot read
  below 1 in 20,001. On tied integer samples of 10 against 10, 9 against 12 and
  11 against 11, scipy's KS p-value read 0.12 to 0.14 higher on average than the
  count of every split, and disagreed on p < 0.05 in 31 of 340 pairs; the random
  splits disagreed in none.
- A fiber's curvature no longer depends on the direction it was traced in.
  Each point's two chords end at the first track point at least half a window
  away on either side alike (`measure.fiber_curvature_profile`), where the
  window reached a full half window ahead of a point but as little as a quarter
  window behind it. Together with the symmetric cross-sections above, the mean
  curvature of a fiber traced the other way now agrees to within 1e-11; on the
  three bundled scans it differed by a median of 7 % to 21 % and by up to 122 %.
  A point within half a window of either end has no curvature, so one fiber on
  each of two scans no longer has one. **Curvatures change from this
  version.**
- The height statistics of a connected fibril leave out the samples within one
  apparent width of a connector bridge, as they already did at a cut end
  (`measure.height_sample_mask`): a bridge spans the crossing the fragments
  were cut at, and the samples beside it are partly the other fiber's height.
  When too few samples would remain, the bridge neighbourhood is given back
  before the cut ends. On the fibrils the automatic connection search builds on
  the three bundled scans, together with the changes above, the maximum height
  fell by more than 20 % on 3 of 14 fibrils of the tunicate scan (by up to a
  factor of 1.95) and 4 of 34 of the NDTOC scan (1.48), and none of 3 of the
  higher-plant scan; the median height moved by at most 0.6 %, 4.3 % and 30 %
  on the higher-plant, tunicate and NDTOC scans. **Heights of connected
  fibrils change from this version.**
- The pooled height distribution — GUI03's `pixel` unit, `cli.py heights` and
  `measure.skeleton_height_values` — reads the calibrated image at the
  skeleton pixels, without tracing fibers or placing a centerline. It leaves
  out the 3×3 around each branch point and the skeleton closer to it than one
  apparent width (the median the analysis recorded), measured along the
  skeleton, where the other fiber's skirt raises the height
  (`docs/validation.md` §4.11). A manual exclusion drops the piece of
  skeleton holding its anchor; a saved connection, which adds only
  interpolated bridge heights, changes no sample. Pieces shorter than 10
  pixels, skeleton L-corners and pieces that cannot be traced are no longer
  dropped, and each height is the skeleton
  pixel's rather than the crest height of the centerline. GUI03 warns when a
  group pools bundles of different pixel sizes, because a finer pixel size
  contributes more pixels per micrometer of fiber. **Pooled height
  distributions change from this version.**
- GUI04's height filter cuts every fiber of the measured population, with the
  exclusions and any connection applied, into its in-band runs
  (`fiber_connector.filter_fibers_by_height`), whether or not anything in the
  image is connected. With nothing connected it rebuilt the band from the whole
  stored skeleton (`FiberTrackingImage.specific_height_fibers`), so excluded
  fibers came back while the filter was on (10 pieces, 725 nm, on the
  higher-plant scan and 4 pieces, 470 nm, on the NDTOC scan after excluding the
  longest fiber), and a fiber's pieces were tested on the calibrated pixel
  heights and kept the stored kinks, whereas with a connection anywhere in the
  image they were tested on the crest heights and judged again. **GUI04's
  height-filter rows, and the CSV exported with the filter on, change from this
  version.**
- GUI04 refuses to exclude fibers while the height filter is on. A row is then
  a piece cut out of a fiber, while an exclusion names a whole fragment, so
  excluding a row removed the whole fragment it came from or, for a piece
  centred on a connector bridge, nothing at all.
- Excluding a connected fibril in GUI04 records an anchor for every fragment of
  its chain. The fragments were found by overlap, a fragment counting when more
  than half of its pixels lay on the fibril, which missed a short fragment
  trimmed at both of its junctions; that fragment stayed in the population as a
  fiber of its own (3 of the 34 automatically connected fibrils of the NDTOC
  scan). Exclusion files written before this version keep their content.
- GUI04 asks for the scan size when it opens a bundle that records none, as
  `cli.py process` writes without `--scale-um`, and measures the bundle as a
  square scan of the entered size. It measured such a bundle at whatever the
  scale fields held from the dataset opened before, logged like a recorded
  size, so the same bundle measured 2.5 times longer after a 5 µm bundle than
  after a 2 µm one. Cancelling the question leaves the loaded dataset as it was.
- Cancelling a dataset switch in GUI04 at the question about unsaved exclusions
  and connections leaves the loaded dataset as it was. Putting the file list's
  selection back on that dataset started loading it again, so the question came
  back after every Cancel.
- A scale committed in GUI04's scale fields measures a bundle that records a
  scan size until the dataset is opened again. Every re-analysis reset the
  fields to the recorded size, so a typed scale changed nothing. When the
  entered Y/X ratio differs from the recorded one, GUI04 warns that the
  centerline and the kinks stay in the geometry they were placed in, so lengths
  and kinks rest on different aspect ratios. The bundle itself is not changed.
- GUI04's overview title gives the number of excluded fragments
  (`excluded fragments: N`). It read `N excluded`, while one exclusion is
  recorded per fragment, so excluding one connected fibril of 6 fragments read
  `6 excluded`. Excluding every fragment of a connected fibril is logged as
  removing the fibril rather than as splitting it.
- A connected fibril is built running from its lower-numbered fragment to its
  higher-numbered one, whichever way its chain was stored
  (`connect_selection.resolve_plan_chains`). The kink rule samples a line from
  its first point, so the same fibril joined by hand from either of its two
  fibers, or stored the other way round, could carry different kink angles (by
  up to 0.54° on the bundled scans) and, on one fibril of the tunicate scan, a
  different kink count (13 and 14). **Kink counts, angles and densities of
  connected fibrils, in GUI04 and in GUI03 reading a saved connection file, can
  change from this version.**
- Fiber Morphology Statistics (GUI03) no longer applies saved exclusions to a
  bundle analyzed again since they were saved. An exclusion names a pixel and
  records no skeleton, so with 「除外を適用」 checked and 「連結を適用」 cleared,
  and for the skeleton-pixel heights, it was applied to the new skeleton without
  notice and could exclude another fiber or none. The connection file saved
  with it records the skeleton, and `measure._exclusion_anchors` now checks it
  as `measure_bundle` checks a connection: such a bundle is reported as failed
  to load. Results change only for those bundles, which are no longer measured.

### Removed

- `centerline.HALF_MAX_CENTERLINE` is now `HALF_MAX_025W_CENTERLINE`, so
  that every line's name states its smoothing. The old name is removed
  without an alias.
- `bundle_schema.PIXEL_LENGTHS_KEY`, `pipeline.pixel_lengths_nm` and the
  `PipelineResult.pixel_lengths_nm` field are removed, because the pipeline
  no longer writes or reports those values (see Changed).
- `measure.fiber_kink_angle` is removed: a per-fiber median of kink angles
  describes no property of the fiber, and nothing in the analysis called it
  any more (see Changed).
- `measure.collect_skeleton_height_profiles` is removed, because GUI03 no
  longer offers the length-weighted height distribution it backed (see the
  `length` unit below).
- `measure.MIN_HEIGHT_SAMPLES`, the fewest height samples below which a
  fiber's height statistics took back the samples near a cut end or a bridge:
  the statistics no longer take them back (see Fixed).

- The console commands `afm-analyzer` and `afm-analyzer-cli`, which started
  `Main.py` and `cli.py`: neither file is installed any more (see Changed). Run
  `python Main.py` and `python cli.py` from the checkout instead.
- GUI03's `length` aggregation unit for `height`, which weighted each skeleton
  pixel by the contour length it represents. Counting skeleton pixels already
  weights a fiber by its length; what the weighting added was the longer reach
  of a diagonal step and a common scale across pixel sizes, and GUI03 now warns
  about mixed pixel sizes instead (see Fixed). `afm_nanofiber_analyzer.measure.HEIGHT_ONLY_SCALE_UM`
  is removed with the traced height collection that used it.
- GUI03 no longer reads the per-fiber CSVs GUI04 exports (its `fiber csv`
  input). A population curated in GUI04 reaches GUI03 through the bundle's
  `_excluded.json` and `_connect.json` sidecars, which 「除外を適用」 and
  「連結を適用」 apply. GUI04 and `cli.py measure` still write the CSV, and
  `measure.read_fiber_csv` still reads it.

## [2.0.1] - 2026-09-17

### Fixed

- 2.0.0 could save a bundle that cannot be opened. With blosc2 4.3.3 or
  earlier, a bundle in which `kp`, `dp`, `ka`, `up` and `ke` are all empty
  (an image with no kink and no bend left unjudged next to a fiber end) was
  written without error, but its `up` array could not be read back by any
  blosc2 version, so everything that reads the kink arrays — GUI03, GUI04,
  and `cli.py measure`, `heights` and `validate` — stopped with
  `RuntimeError: Could not get the schunk from the cframe`. The fault is in blosc2's writer; 4.4.1 is the oldest release verified
  to write such a bundle correctly, and **blosc2 4.4.1 or later is now
  required**. A bundle written this way is not recoverable: analyze the
  input again with this version. Bundles that could be opened are
  unaffected, and **analysis results do not change**.

- `save_bundle` now reads every array back before it replaces the
  destination, and raises `OSError` if one cannot be read or differs from
  what was written. A blosc2 fault of this kind now stops the analysis when
  the bundle is saved, instead of leaving a broken file to be found later.

### Removed

- Support for Python 3.10. The last blosc2 release for Python 3.10 is 4.3.3,
  which has the fault above, so 2.0.0 never worked reliably on it. Python
  3.11 or later is now required (`requires-python`, the `run_venv` launchers,
  and the README), and the CI tests run on 3.11 and 3.13.

## [2.0.0] - 2026-09-17

### Changed

- Between releases, the version string now carries a `.devN` suffix
  (PEP 440), for example `2.0.1.dev0` after this release, and bundles written
  by that code record it as `software_version`. Until now, code changed after
  the 1.0.0 release still reported `1.0.0`, so **a bundle that records
  `software_version = "1.0.0"` may come from the 1.0.0 release or from any
  later unreleased code**, whose results can differ from 1.0.0. A bundle
  recording `2.0.0` comes from this release.

- Kinks are judged by a new rule on a new line. **Kink counts, kink angles,
  contour lengths, heights, straightness and curvature change from this
  version**, so results are not bit-identical to earlier releases.

  Fibers are drawn and measured along a **half-maximum centerline** placed on
  the height image (`lib/centerline.py`) instead of along the skeleton pixel
  chain. Each skeleton point is moved, along the normal of the track smoothed
  over a quarter of the fiber's apparent width W, to the midpoint of the two
  positions where the height cross-section falls to half its maximum. GUI04's
  display, contour length, curvature, straightness, the height profile and kink
  detection all use this one line. The skeleton still decides which pixels form
  one fiber and where fibers are cut, and its pixels remain the key that the
  exclusion and connection sidecars refer to, so existing sidecars keep
  working. The skeleton is the medial axis of the binarized mask and swings
  with the mask boundaries instead of following the fiber: below a Y junction
  on the bundled higher-plant TOC scan it put a 118° kink on a straight fiber,
  which is gone. The half-maximum midpoint was chosen over the crest because a
  twisted fibril with an anisotropic cross-section swings its crest from side
  to side.

  A kink is now a bend whose **excess turning** — the turning within ±0.75 W
  less what the fiber's own curvature on the flanks beside it accounts for —
  reaches 180° minus `kinkangle_deg` (30° at the default 150°). Every length in
  the rule is a multiple of W. A bend within 1.5 W of a fiber end is not
  judged: it is stored separately, and GUI04 draws it as a grey hollow circle
  but never counts it. The polyline decomposition is gone, so
  `kink_decompose_px` is no longer read; the field stays so parameter files
  still load. How a kink's angle is read is described in the entry
  "A kink's angle is read from the arms beside the bend" below.

  Against a reference marked by eye on the height images of the bundled scans
  (64 clear kinks over five scans), the previous rule found 52, displaced 4,
  missed 8 and reported 76 bends matching no mark; the new one finds 58,
  merges 1 with a neighbour, displaces 2, misses 3 and reports 64 (the entry
  on keeping a fiber's centerline on the image raises the found kinks to 60).
  On synthetic scans with known geometry
  (2 nm pixels), zigzags are found 34 of 40 (previously 33), same-sense corner
  pairs 16 of 16 (15), false bends on arcs and meanders fall from 31 to 12, and
  on twisted ribbons from 2 to 0. On the bundled scans the total contour length
  falls by 0.7–2.2 % per scan, because the line no longer carries the
  skeleton's staircase and is measured as a Euclidean polyline; the median
  change in per-fiber median height is −0.2 to +0.8 % per scan; the tunicate
  scan reports 72 kinks where it reported 69. Straightness is now the Euclidean
  chord over that length (0.9994 on a synthetic straight fiber).

  The bundle format version is now **1.1**: `kp` and `ka` keep their shape but
  are judged by the new rule on the new line, `dp` is written empty, and the
  optional key `up` holds the bends not judged next to an end. A bundle written
  by an earlier version is still read, and is drawn and measured along its
  skeleton track as before; a fibril reconnected in it is judged by the earlier
  rule, so one image never carries two rules. GUI04, GUI03 and `cli.py` say
  so, and re-analyzing the bundle in GUI01 moves it to the new line and rule.
  An earlier release refuses a 1.1 bundle instead of misreading it.

- GUI04's overview draws the kinks of the fibers on screen at their points on
  each fiber's line, reconnected fibrils included, instead of the bundle's
  copy at skeleton-pixel corners.

- A kink's angle is read from the arms beside the bend, and the excess
  turning it was judged by is stored with it. **Kink angles change from this
  version**; kink positions and counts do not.

  `ka` holds the interior angle between the two arms beside each bend
  (`KinkDetector.judge_line`), read from the heading one width long starting
  half a width beyond the apex and cut short at the next bend, rather than
  180° minus the excess turning, which reads low on sharp corners because the
  probe rounds the apex: on synthetic corners with a 10 nm probe the median
  angle error fell from 7.5° to 1.9° at an apparent width of 5.5 px. The
  excess is written to the new optional key `ke`, one value per kink, so the
  quantity the rule tested still travels with the arrays; `Fiber.kink_excess`
  carries it and `KinkJudgement` returns it. Both belong to bundle format
  1.1, which this release introduces.

  A per-line noise floor for the excess (`kink_detector.NOISE_SIGMAS`) was
  implemented and evaluated against the visual reference and a synthetic
  width-by-noise sweep (`scripts/kink_reference_score.py`,
  `scripts/kink_rule_sweep.py`), and ships off: it removed clear kinks at
  about half the rate it removed false detections, which on the bundled scans
  are rounded bends and tangles rather than noise. The sweep also records
  where the rule applies: from an apparent width of about 3 px upward; a
  fiber 2 px wide cannot have its width measured and yields no kink.

- A fiber's height is the crest of its cross-section, and height statistics
  and kink density are taken over what was actually measured and judged.
  **Median and maximum heights, kink densities and endpoint counts change
  from this version**; contour lengths, kinks and their angles do not.

  `Fiber.height` is now the maximum of each height cross-section
  (`centerline.CenterlineResult.crest`) instead of the image interpolated at
  the line: the line sits at the half-maximum midpoint, which on an asymmetric
  section lies beside the top, and bilinear interpolation cannot reach a peak
  between pixel centres, so heights read low. The median, maximum and new 90th
  percentile (`height_p90_nm`) leave out the last width at an end that is a
  cut at a crossing rather than a fiber end — `remove_bp` clears only a 3×3
  neighbourhood, while the other fiber's skirt extends about a width — and
  the bridges the fiber connector interpolates (`measure.height_sample_mask`);
  GUI04's height profile draws the excluded samples dashed and reads its
  median and maximum guide lines from the same samples as the table. Kink
  density divides by the judged length, the contour less 1.5 W at each end,
  because the rule judges nothing closer to an end; a fiber shorter than 3 W
  now shows a blank density instead of 0. A reconnected fibril's endpoint
  count reports its real fiber ends: an outer fragment that ended at a
  crossing is still a cut there, where it was always counted as an end.

  Each fiber now carries the apparent width W its kink rule was scaled by
  and whether that width was measured or the 8 px fallback was substituted
  (`Fiber.width_px`, `Fiber.width_measured`), the per-point reliability of
  its line (`Fiber.line_reliable`), and which height samples are measured
  rather than interpolated (`Fiber.height_measured`). The fiber table gains
  `p90 (nm)`, `unjudged`, `W (nm)` (blank when the fallback was used) and
  `reliable` columns; the fiber CSV appends `height_p90_nm`,
  `apparent_width_nm`, `width_measured`, `line_reliable_fraction` and
  `unjudged_count`, and still reads the two earlier column sets. GUI04 logs the
  image's median W and how many fibers used the fallback, and the bundle
  records the same summary under the optional vlmeta key `apparent_width`
  (`bundle_schema.APPARENT_WIDTH_KEY`; the format version is unchanged).

  When the scan size is known, the bundle also records what every pixel-unit
  setting amounted to in nanometres on that scan, under the optional vlmeta
  key `pixel_lengths_nm` (`pipeline.pixel_lengths_nm`), and GUI01 logs the
  main ones after each file. The stages are pixel-based on purpose, so the
  same parameter file prunes a 12 px spur of about 23 nm on a 2 µm scan and
  about 117 nm on a 10 µm one; the record makes that visible when bundles of
  different scan sizes are compared. No analysis result changes.

### Fixed

- `Segmenter._remove_nonlinear_objects` now judges each component on its own
  pixels, and `Segmenter._remove_connecting_fragments` now iterates the real
  component labels. **No analysis output changes**: the final binarized mask is
  bit-identical on all 22 real scans tested, and
  `tests/strict_regression_golden.json` is untouched.

  The linearity filter asks, per component, "is this line-like enough to
  keep?", and answered it from `out_binary_image[top:top + height, left:left +
  width]` — the whole mask inside the component's bounding box, not the
  component. A bounding box is axis-aligned, so a diagonal fiber's box is large
  and mostly empty and neighbours land in it often. Their outlines entered the
  Canny edge map and so both the numerator (Hough votes) and the denominator
  (edge pixels) of `s_ratio`, and `np.sum(target)` counted them too. A
  component's verdict could therefore depend on what happened to lie near it.
  The crop is now `label_image[bbox] == i`.

  The weak-connection cleanup looped `range(n_labels - 1)`, i.e. labels
  `0 .. n-2`. `connectedComponentsWithStats` numbers 0 as the background and
  the components 1..n-1, so the loop entered the background and never reached
  the highest label. Entering the background is harmless — its area never meets
  `area_min_connecting`, and clearing background pixels is a no-op — but the
  skipped label is a real component, and since OpenCV numbers in raster order
  it is the bottom-most one, so exactly one component per image escaped the
  cleanup for a reason unrelated to its size. The loop now reads
  `range(1, n_labels)`.

  Measured before changing anything, over 22 real scans (the three bundled test
  scans plus 19 further unpublished scans), each run with the parameters
  recorded in its own `_param.json`: 3318 components, 1726 of them
  linearity-tested. 341 tested components (20%) had a neighbour inside their
  bounding box; the shift it put on `s_ratio` had a median of 0.027 and a
  maximum of 0.97, so only components already sitting near `h_sratio` could
  change side. Exactly one did, on the bundled NDTOC scan: a 410 px object at
  the bottom edge whose `s_ratio` moved from 0.516 to 0.458 across the 0.5
  threshold. Rendering it over the calibrated height image showed it peaks at
  1.33 nm, below the 1.8 nm `low_threshold`, so `remove_low_component` deletes
  it at the next stage either way. Running both variants through to the final
  binarized mask confirmed this directly: 0 differing pixels on every one of
  the 22 scans.

  The cleanup path is off by default (`apply_no_connecting` is false in every
  recorded `_param.json`), so it did not run in any of those analyses. Forced
  on, the skipped label qualified for removal on 3 of the 22 scans; the objects
  were 1 to 3 pixels — two at background level (0.58 and 0.59 nm) and one a
  sliver erosion had carved off a real fiber's edge, which the following
  dilation restores.

  **To restore the previous behavior**, revert exactly two expressions in
  `lib/segmenter.py`: in `_remove_nonlinear_objects`, `target =
  label_image[top:top + height, left:left + width] == i` back to
  `target = out_binary_image[top:top + height, left:left + width]`; and in
  `_remove_connecting_fragments`, `for i in range(1, n_labels)` back to
  `for i in range(n_labels - 1)`. Nothing else depends on either change.

- A fiber GUI04 builds itself — a fibril reconnected from fragments, or a
  sub-fiber cut out by the height filter — now has its kinks judged by the
  thresholds the scan was analyzed with, instead of the `KinkDetector`
  defaults. **Kink counts, positions and angles on those fibers change for any
  scan analyzed at a `kinkangle_deg` other than 150 or a `kink_decompose_px`
  other than 3**; at the default settings nothing changes, and a fiber the
  connector passes through untouched was never affected either way because its
  features come from the bundle.

  The connector has to recompute, because joining two fragments creates a
  corner that exists in neither of them and retires the fragment ends that
  were never fiber ends. But it built its detector with a bare
  `KinkDetector()`, so the recomputed fibers were judged at 150 degrees while
  the fragments beside them in the same image carried the user's own
  threshold. Re-analyzing the bundled tunicate CNF scan at 130 degrees and
  reconnecting, the 15 fibrils carried 52 kinks against the 22 that threshold
  gives, while the 30 fragments no chain claimed carried 9. Inspected against
  the calibrated height image, the extra ones are bends of 136 to 149 degrees
  on fibrils that curve smoothly — exactly what setting 130 degrees asks the
  analysis not to report.

  The thresholds now travel with the arrays they explain: `process_file`
  already recorded the whole parameter set in the bundle's `params` metadata,
  and `lib.measure` reads `kinkangle_deg` and `kink_decompose_px` back out of
  it onto the tracking image. They are deliberately not read from the
  `<input_stem>_param.json` sidecar, which is the analysis input and stays
  editable afterwards, so an edit there would change a fibril's kinks with no
  re-analysis. A bundle written before a threshold was recorded lacks it and
  falls back to the default that run used, so existing bundles measure exactly
  as before.

- A kink is now reported only where the bend is larger than the error bar on
  measuring it. The decomposition localizes a vertex only to within
  `threshold_distance` of the true path, so a vertex displaced by that much
  across an arm of length `A` moves the interior angle by about
  `2 * threshold_distance / A`; a candidate is kept only where
  `pi - angle` exceeds that. **Kink counts, kink positions and kink angles
  change from this version**, so results are not bit-identical to 1.0.0. On
  the bundled scans the count falls from 10 to 5 (higher-plant TOC), 81 to 69
  (tunicate CNF) and 96 to 74 (Bruker NDTOC); nothing else in the pipeline
  moves, so lengths, heights, straightness and curvature are unchanged.

  This replaces a fixed minimum arm length of `threshold_distance` index
  steps, which was three pixels against a fiber whose own mask is 7.5 to 9
  pixels wide — an angle measured over less than half a fiber width, with no
  tangent support at the scale the decomposition resolves. The fixed rule was
  wrong in kind, not only in value: how much support an angle needs depends on
  how sharp it is. A 120 degree bend is 60 degrees clear of straight and
  survives on a short arm, while a 149 degree bend is 31 degrees clear and
  needs three times as much before it can be told from vertex jitter. Both
  sides of the new rule are in radians with the pixel units cancelling, so it
  also means the same thing at any scan size, which a pixel count does not:
  three pixels is 5.9 nm on a 2 um scan and 14.7 nm on a 5 um one.

  What it removes is dominated by the terminal arms. A track endpoint is a
  decomposition vertex by construction, so a terminal arm can be one pixel
  long, and after branch-point removal most endpoints are not fiber ends but
  cuts at a crossing, where the mask is least symmetric about the ridge: 46 to
  68 % of track ends on the bundled scans lie within 3 px of a branch point.
  Checked against the calibrated height image on the higher-plant TOC scan,
  all five removed kinks are ones the height ridge has no bend at — a rounded
  tip the skeleton turns into, a low mask skirt the skeleton falls into, a
  junction the track ends in, a smooth hook that had been reported twice, and
  a gradual arc — while all four kinks that do correspond to a bend of the
  ridge are kept. On the Bruker NDTOC scan, 18 of the 22 removed kinks are
  likewise absent from the ridge.

  This does not make every reported kink a real one. 43 % of what survives on
  the NDTOC scan still sits where the ridge has no bend, because those bends
  are sharp — 115 to 136 degrees — and a sharp angle clears its error bar even
  on a short arm. What is wrong there is the centerline, not the angle: the
  skeleton is the medial axis of a thresholded mask, so wherever the mask is
  not symmetric about the ridge the centerline is displaced and genuinely does
  bend. That is a separate fix and this one does not attempt it.

### Added

- `docs/algorithms.md` and `docs/algorithms.ja.md` explain what the four
  preprocessing stages compute — background calibration, binarization,
  skeletonization, kink detection — what each parameter changes, and why the
  non-obvious decisions were made, referencing the source by symbol name. The
  English version is published on the documentation site beside the API
  reference. No analysis behavior changes.

  The reasoning behind each stage was recorded only in the code comments,
  where it is reachable by someone reading that function and by nobody else. A
  user citing a fiber length had no document tying the number to the rules that
  produced it, which is what "black box" means in practice for research
  software.

  Documentation that has silently gone stale is worse than none, because it is
  read as authoritative, so the pair is held to the code mechanically rather
  than by intention. `tests/test_algorithm_docs.py` checks that every project
  symbol the documents name still exists, that every `ProcParams` field and
  every `bg_method` value is documented, that the two language versions share
  one heading skeleton, and it fingerprints the four algorithm modules with
  comments and docstrings removed — so editing a comment does not fire, while
  changing what the code computes fails the suite until the explanation has
  been reviewed. `scripts/check_algorithm_docs.py`, added to
  `.githooks/pre-commit`, gives the same warning at commit time. The rule the
  two mechanisms serve is `AGENTS.md` section 8.13.

- `ProcParams.kink_decompose_px` records the perpendicular tolerance of the
  piecewise-linear decomposition a kink angle is measured on. It was a constant
  inside `KinkDetector` that nothing passed and nothing wrote down, so the
  scale a kink was judged at did not appear in `<input_stem>_param.json` and a
  result could not be reproduced from its own sidecar. The default is the value
  it always had, so no analysis output changes; a parameter file written before
  this version loads with that default, as any missing key does.

  It is left in pixels, like `spur_length` and `branch_length`. Pixels are the
  wrong unit in principle — three pixels is 5.9 nm on a 2 um scan and 14.7 nm
  on a 5 um one — but on the three bundled scans the fiber mask measures 7.5 to
  10 px across, so the same three pixels land at 0.3 to 0.4 of a fiber width on
  every one of them, and there is no measurement here showing that a
  width-derived value would read any differently. Recording the number is what
  was missing; changing it is a separate question that needs its own evidence.

- A negative control for kink detection, built on synthetic scans whose fiber
  centerline is an analytic curve (`tests/synthetic_fibers.py`). Every other
  check compares the pipeline against a real scan, where nobody knows how many
  kinks a fiber truly has, so a change in the kink count reads as neither
  better nor worse. Here the answer is known by construction: a straight,
  circular or tapering fiber has no kink, and a two-armed fiber has exactly one
  at a known place, which makes a false positive and a miss separately visible.
  `tests/test_synthetic_negative_control.py` pins that a smooth fiber yields no
  kink, that a 145 degree bend is found where it is, that a 165 degree bend is
  not reported, and that the tracked centerline stays on the fiber.

  `scripts/kink_false_positive_sweep.py` sweeps noise, tip radius, curvature,
  taper, background roughness, crossings and clutter, and reports false
  positives per micrometre together with the recall of the known kink. The two
  are never reported apart: recall on its own improves monotonically as a
  threshold loosens. Height formation follows the AFM forward model — the ideal
  fiber surface dilated by the probe apex, not blurred — and the background
  roughness is matched to what the bundled scans carry after calibration,
  because a symmetric or noiseless background cannot produce the mask asymmetry
  that displaces a thinning-based centerline. The generated scans reproduce the
  trade-off, not the real failure rate; the script's docstring says what the
  numbers may and may not be used for.

- GUI04 can connect skeleton fragments into whole fibrils by hand, and saves
  the connection result beside the bundle for GUI03 to apply. "自動連結"
  searches for continuations and adopts what it finds; "手動で連結…" offers,
  for one selected fiber, the candidates near its ends — with the distance,
  the angle, and whether the automatic search's gates accept each one — so a
  continuation the automatic gates declined can still be joined by eye.
  "連結を解除" takes a fibril back apart, and "連結を取消" walks back one
  connection decision, including a whole automatic run.

  These are buttons rather than a checkbox because what they produce is a
  result that is kept. Pressing "自動連結" again discards the current
  connection (it asks first), and editing a threshold now changes nothing
  until the next press instead of re-analyzing the dataset behind the user.

  "除外・連結を保存" writes `<stem>_excluded.json` and `<stem>_connect.json` in
  one press, and GUI03's new "連結を適用" checkbox measures the whole fibrils
  the Fiber Tracker was showing instead of the skeleton fragments. The two
  sidecars are never written separately: they are read together, so a pair
  recorded at different moments would describe a population that was never on
  screen: saving the connection, turning it off, curating as fragments and
  saving the exclusions made GUI03 aggregate 29 whole fibrils where the window
  showed 56 fragments, unsignalled. The unsaved-work guard on leaving a dataset
  now covers the connection as well, which it did not before.

  A population curated in GUI04 therefore reaches GUI03's `bundle` input
  intact. Previously only the `fiber csv` export carried it, which gave up the
  `pixel` and `length` aggregation units.

  What is stored is which fragments are joined, in what order and orientation —
  not the settings that produced them, and not whether a join was automatic or
  manual. Storing the result is what stops an exclusion from *creating* a
  connection: with `A-B-C` connected and `B` excluded, `A` and `C` stay
  separate, where re-running the search joined them because `C` had become the
  only remaining candidate — a fibril nobody chose, appearing as a side effect
  of discarding a speck of debris. A recorded chain can be cut by an exclusion
  and never extended.

  The record is the join structure, not the geometry: fragments are named by an
  anchor pixel on their track, and the fibril is docked again at measurement
  time. Storing the pixels would be a cache that can disagree with the bundle
  beside it — re-analyzing the bundle changes the skeleton, and a stored track
  keeps "working" while describing a skeleton that no longer exists, whereas an
  anchor matches no fragment and fails loudly. The file also carries a
  fingerprint of the skeleton it was built on, so that check is immediate
  rather than waiting for the anchors to miss.

  Connection is per bundle, so a folder can be curated one bundle at a time.
  GUI03 logs how many bundles in each folder carried a connection, because a
  partially curated folder is otherwise invisible in the result. Uniformity
  across compared groups is not enforced: `clusters_range` is in pixels, so the
  same value is a different physical gap at a different scan size.

  `lib/fiber_connector.py` is split into a search (`plan_from_auto_connect`)
  and a construction (`build_connected_fibers`) for this, which is what lets
  the decision the search reaches be stored and rebuilt without searching
  again. The split is bit-identical to the previous connector on two real
  scans. One behavior does change: a fragment no chain claims is now passed
  through untouched instead of being rebuilt, so adding one join no longer
  perturbs unrelated fibers. Length, height, and kink count are unaffected;
  `EP count` is corrected, having previously been forced to 2 even for a
  fragment whose second end is a cut at a crossing rather than a real endpoint.

- GUI04's fiber table selects like Explorer: shift-click or drag for a range,
  ctrl-click to add or remove single rows. "選択を除外" acts on the whole
  selection, and "直前を取消" takes the whole batch back in one press, because
  the unit of undo is one exclusion click rather than one stored record. Every
  selected fiber is framed in the overview — the focused row solid, the rest
  dashed — so a batch can be checked against the image before it is applied.

  Debris and scan-line artifacts are judged in groups while looking at the
  overview, and excluding them one row at a time was the slowest part of
  curating a scan.

  "個別表示", "選択へズーム", and the export filenames follow the focused row,
  the one the user last clicked, so they stay unambiguous with several rows
  selected and no longer need a single-selection rule.

- GUI04 reports what fiber connection did: `ファイバー連結: 断片 61 本 →
  フィブリル 31 本（30 件連結）`. The feature used to be silent about its
  result — the log said it was enabled and nothing more — so a run that joined
  nothing looked exactly like a run that joined everything. `MeasureResult`
  gained `curated_count` (fibers left after exclusions, i.e. the number that
  entered reconnection) for it; the difference from the fiber count is the
  number of joins.

  When a run joins nothing and the user has just pressed the checkbox, a dialog
  says so. Joining nothing is a legitimate result, not an error — a well
  dispersed specimen has no fragments to rejoin — so the checkbox is left as
  the user set it, and the dialog never appears on a dataset switch, where it
  would interrupt every load.

- `tests/test_translations.py` now fails when a translation names a
  `str.format` placeholder its source string does not have. `pybabel update`
  carries a similar older translation over as a fuzzy match together with its
  placeholders, which raises `KeyError` in that language only, at the moment
  the message is shown — a path a Japanese-locale test run never reaches. Two
  such entries were caught and fixed while adding the batch-exclusion message.

- `straightness`, `curvature`, and `kink density` columns in the GUI04 fiber
  table, with `lib.measure.fiber_mean_curvature`, `fiber_kink_angle`, and
  `fiber_kink_density`.

  GUI03 shows its quantities only pooled into a distribution, which gives no
  way to judge whether an individual value is right; the fiber table puts each
  one beside the fiber it describes, and selecting a row highlights that fiber
  in the overview, so a number can be read against the shape it came from. The
  new `lib.measure` functions are the single definition of each quantity,
  called by both GUI04's table and GUI03's collection path, so the two windows
  cannot drift apart. A test now fails if a GUI03 quantity has neither a GUI04
  column nor a recorded reason for having none.

  `kink angle` is that recorded exception. A cell holds one number, but the
  kinks along a fiber are distinct defect events rather than repeated
  measurements of a single fiber property the way height pixels are, so a
  per-fiber summary of them describes no property of the fiber; for most fibers
  it degenerates as well, since a fiber usually carries zero or one kink. The
  individual angles are exported in full by the CSV.

  A curvature cell can be blank, for a fiber shorter than the curvature window,
  where 0 would read as perfectly straight. A kink density of 0 is shown,
  because zero kinks over a measured contour length is a real measurement. The
  log reports how many fibers the curvature window excluded.

  `lib.ui_tools.create_scrolled_treeview` gained an `hscroll` option, used
  here. A Treeview requests the sum of its column widths, so ten columns
  pushed the paned divider far enough to force the AFM overview and its
  buttons out of the window.

- GUI03 `curvature`, with `lib.measure.fiber_curvature_profile` and
  `collect_fiber_curvature`.

  Curvature is the mean turning rate along a fiber over an arc window, exposed
  as the "曲率窓" entry. A window is unavoidable: a skeleton step is
  orthogonal or diagonal only, so at the pixel scale the turning angle is
  quantised to multiples of 45 degrees. Measured against digitised arcs of
  known radius, a 20 nm window returned 19.4 rad/µm whatever the true
  curvature — a noise floor, not a measurement — and 50 nm was erratic
  (-30%, -19%, +46% across three radii), while 100 nm and above settled to a
  consistent 13-19% low. The residual is the contour-length metric
  over-measuring strongly curved digitised paths (+15-21% at 1.5 rad of total
  turn, +0.8% at 0.15 rad); the turning angle itself is exact. The default is
  100 nm because a larger window drops every fiber shorter than it, and with
  median fiber lengths near 200 nm a 200 nm default would silently halve the
  population. The log reports how many fibers each window excluded.

  Two quantities were implemented alongside curvature and then dropped before
  release, both because they describe the preparation rather than the fibers.
  The specimen this software analyses is a dispersion drop-cast onto the
  substrate and dried. `orientation order S` (the 2D nematic order parameter
  over one image's fibers) would have measured the number of traced fibers,
  since drop-cast fibers have no preferred direction. `network density` (total
  traced contour length per scanned area) would have measured the dilution,
  the drop volume, and where in the dried droplet the scan was taken — and
  because it aggregated per image, GUI03 would have run rank tests on it and
  produced publication-shaped p-values for a difference in sample preparation.

- A GUI03 `straightness` quantity, which divides the length of a digitised
  straight line between a fiber's endpoints by its contour length, both
  measured with the same corrected chain-code metric. That matters because the
  metric reports a straight digitised path as roughly 5% shorter than its
  Euclidean chord — measured directly, chord over contour is 1.0549 for a
  horizontal or vertical line and 1.0554 for a 45-degree one — so a raw ratio
  would put a straight fiber at 1.055 instead of 1.

  Straightness is exported as a `FiberStats` field and a new CSV column, so it
  reaches GUI03 through a curated GUI04 export as well as through a bundle. A
  CSV written by 1.0.0 still reads, with straightness left undefined:
  rejecting an older export would strand curation work that is still valid for
  every other column. It needs the pixel size to compare a chord against a
  contour length, and is undefined without one rather than silently zero.

- A CSV export for the GUI03 comparison table, carrying both the raw and the
  Holm-adjusted p-values. The adjusted value is what a conclusion rests on, but
  only the raw one lets a different correction be recomputed later.

- A between-group comparison table in GUI03, and `lib/group_compare.py` behind
  it. The per-group statistics describe each group on its own, which left the
  reader to judge from two medians whether a difference exceeds the spread.
  Every pair is now tested with a two-sided Mann-Whitney U and a two-sample
  Kolmogorov-Smirnov test — both rank-based, because these distributions are
  right-skewed and a t-test's normality assumption does not hold — with Holm
  correction across all pairs, since testing every pair of four groups at 0.05
  finds a "difference" about a quarter of the time with none present.

  Cliff's delta accompanies them as an effect size, because a rank test's
  significance grows with sample size while the separation it measures does
  not: with a few hundred fibers per group a negligible difference still
  reaches a small p-value. It is derived from the U statistic rather than by
  counting pairs, which would be quadratic in the sample sizes.

  The tests are offered only for the `fiber` and `image` aggregation units.
  Skeleton pixels, length-weighted points, and several kinks from one fiber are
  not independent observations, so a p-value over them measures how finely the
  images were sampled rather than whether the specimens differ; the other units
  say so instead of producing a number.

- GUI03 plot types `ECDF` and `box` beside the histogram. The ECDF puts every
  group on one axes with no bin width to choose, so a difference cannot be made
  to appear or disappear by rebinning, and the separation between two groups
  reads directly as the horizontal gap. The box is drawn from the quartiles the
  statistics table reports rather than from the raw samples, so the two can
  never disagree — and so the `length` unit's boxes use its weighted quartiles,
  which Matplotlib's own boxplot has no way to compute. The stacked/overlaid
  choice is disabled for both, which place every group on one axes by
  construction.

- Manual fiber exclusion in GUI04, and a GUI03 input path that consumes the
  result. Automatic filters cannot curate a dense network: on a typical
  entangled scan 58 of 60 traced fibers touch a crossing, so the isolated-fiber
  filter leaves nothing to analyze and no rule separates debris and scan-line
  artifacts from real fibrils. Visual judgement is the only option, so GUI04
  gains "選択を除外" to drop the selected fiber from the table, the overview,
  and the CSV export, "直前を取消" to undo the last exclusion (repeatably), and
  a "除外設定..." window that lists them and restores any one or all of them.
  Exclusions are stored in `<stem>_excluded.json` beside the bundle, so they
  survive the session, travel with the data, and can be audited outside the app.
  Changes take effect in the views at once but reach the sidecar only on
  "除外を保存", because that file is an analysis input and a mis-click should
  not rewrite it on its own. Every path out of a dataset — selecting another,
  changing folders, closing the window — offers to save, discard, or cancel,
  so unsaved curation is never dropped silently.

  Each exclusion records an anchor pixel on the excluded fiber's track rather
  than its row number, because turning fiber connection on or off renumbers the
  fiber list while the pixel keeps its meaning — an anchor taken in fragment
  mode still selects the same object once the fragments are connected.

  GUI03 gains an input selector: `bundle` reads `.b2z` as before and applies
  each bundle's exclusion sidecar (a checkbox turns that off, and the log
  reports what was dropped), while `fiber csv` reads a folder of GUI04's
  `_fibers.csv` exports, which are already exactly the fibers a person reviewed
  and kept. Both paths aggregate through the same code, so a curated CSV and
  its bundle give the same distribution. The CSV carries only per-fiber rows,
  so the `pixel` and `length` aggregation units are offered for bundles only.

- `lib/fiber_selection.py`, the exclusion contract (`exclusion_path_for`,
  `fiber_anchor`, `excluded_flags`, `load_exclusions`, `save_exclusions`), and
  `lib.measure.read_fiber_csv` / `collect_fiber_stats_from_csv`, which read
  `write_fiber_csv` output back into `FiberStats`. `collect_fiber_stats` and
  `collect_skeleton_height_profiles` take `apply_exclusions`, defaulting to
  `False` so an existing sidecar never silently changes what `cli.py measure`
  reports for a bundle nobody asked to curate.

- GUI03 compares three morphological quantities besides height: `contour
  length`, `kink angle`, and `kink density` (kinks per micrometer of contour).
  These are the quantities dedicated fiber-tracking software reports for this
  class of sample, and kink geometry in particular is what nanocellulose
  studies use to characterize processing damage — the pipeline already
  detected it, but only GUI04 could show it, one fiber at a time, with no way
  to compare groups. Height still comes from the calibrated image at
  skeletonized pixels; the other three come from the same per-fiber
  measurement `cli.py measure` and GUI04 use, so they require a bundle with a
  recorded scan size and take noticeably longer to compute.

- A GUI03 `length` aggregation unit that weights each skeleton pixel by the
  contour length it represents instead of counting points equally. Counting
  carries two biases: within one image the skeleton alternates orthogonal and
  diagonal steps whose corrected chain-code lengths differ by about 1.41x, and
  across images the pixel size follows the scan size, so a finely sampled scan
  dominates a pooled distribution. Weighting removes both and makes the
  distribution scale-invariant — the fraction of observed contour length at
  each height rather than the fraction of sampled points. Its sample size is
  reported as a contour length in micrometers, and its raw-value CSV gains a
  `weight_nm` column, without which the exported file would recompute an
  unweighted distribution and silently disagree with the figure.

- GUI03 reports non-fatal notices in the log only, instead of also opening a
  modal dialog after every run. Most notices are routine — samples outside the
  plotted range, a group too small for a histogram shape — so the dialog fired
  on essentially every run, adding a dismissal that told the user nothing the
  always-visible log panel did not already show. A run that produces no data
  at all still raises its dialog.

- GUI03 flags a group whose histogram has too few samples to show a shape
  (fewer than eight) and points at the table's median and IQR instead. This is
  the normal situation for the `image` unit, where a group holds as many
  samples as it holds scans.

- A GUI03 aggregation-unit selector deciding what counts as one sample:
  `pixel`, `kink`, `fiber` (the median within that fiber for height and kink
  angle), or `image` (the median of that image's fiber values). Pooled
  skeleton pixels are not independent observations — a long fiber contributes
  more pixels than a short one, and neighboring pixels of one fiber repeat the
  same object — so a group difference measured that way cannot carry the
  weight a per-fiber or per-image one does. The statistics table and the figure
  annotation therefore report the sample count broken down into samples,
  fibers, and images rather than a single N. The default remains height per
  skeleton pixel, so existing histograms are unchanged.

- GUI03 reports median and interquartile range beside mean, standard
  deviation, and mode, in the table, the figure annotation, and the statistics
  CSV. Fiber morphology distributions are right-skewed (contour length
  especially), and the mode moves with the histogram bin width, so neither
  mean ± SD nor mode alone describes them. The statistics CSV gains
  `quantity`, `sample unit`, `N samples`, `N in range`, `N fibers`, and
  `N images` columns, and the raw-value CSV file names now carry the quantity
  and unit (`<group>_contour_length_fiber.csv`) instead of always `_heights`.
  Kink density is written `µm⁻¹` in figures and `1/µm` in Tk labels and CSV
  headers: `1/µm` straight after a number reads as part of the number
  ("3.40 1/µm"), while the plain Unicode superscript minus is missing from
  Arial — which this project's Matplotlib style asks for first — and draws as
  a blank box, so figures get the exponent through Matplotlib mathtext.

- GUI03 logs what share of the samples falls outside the plotted histogram
  range. The summary statistics describe the whole sample while the bars show
  only the selected range; the share makes that difference visible instead of
  leaving excluded data silently missing from the figure.

- `lib.measure.contour_length_weights` and
  `lib.measure.collect_skeleton_height_profiles`, which return each tracked
  point's height together with the contour length it represents (the weights
  sum exactly to the fiber length). They sample the traced fibers rather than
  the skeleton mask, so their population excludes the branch-point
  neighborhoods removed before tracing.

- `lib.measure.collect_fiber_stats`, the multi-bundle wrapper of
  `measure_bundle` and the per-fiber counterpart of `skeleton_height_values`.
  It shares that failure contract — an unreadable bundle, or one without a
  recorded scan size, becomes an error entry instead of aborting the
  collection — and returns results per bundle so the caller decides whether
  one sample is one fiber or one image.

- Pan and zoom on GUI04's AFM overview, matching GUI02: the matplotlib
  Pan/Zoom toolbar plus a "リセット" button, a "選択へズーム" button, and a
  "番号・枠" toggle for the per-fiber numbers and dashed boxes. On a dense scan
  the numbers overlap into noise at full view, which is what made zoom
  necessary in the first place. Saving the overview exports the region on
  screen, so a zoomed view doubles as a region export.

  Three behaviors make it usable rather than merely present. A background
  rebuild (vmin/vmax, either filter, fiber connection, display mode) now
  restores the current view instead of snapping back to the whole image;
  switching the tick unit or the scan size rescales the axes, so those reset to
  the full view deliberately. Selecting a fiber that lies outside a zoomed-in
  view pans to it at the same zoom level, but only for a selection the user
  made — repopulating the fiber table re-selects row 0 on its own, and
  following that would teleport the view on every filter toggle. Finally, the
  fiber numbers and boxes outside the visible limits are no longer drawn: they
  are the single largest cost in an overview redraw (about 410 ms of 940 ms on
  a 136-fiber 1023x1023 scan), so a zoomed-in redraw drops to roughly 350 ms
  and the toggle removes that cost entirely.

- `lib.ui_tools.build_pan_zoom_toolbar`, which builds a matplotlib navigation
  toolbar stripped to Pan/Zoom. It carries the three workarounds the GUI02
  toolbar had accumulated (re-enable pack propagation so the toolbar does not
  span the figure width, match the ttk theme background on classic tk widgets,
  and unmap rather than destroy the unused buttons, because matplotlib still
  configures Back/Forward during Pan/Zoom). GUI02 now uses it instead of its
  own copy; its toolbar behavior is unchanged.

- A margin around the tracked fiber in GUI04's individual-fiber view, set by a
  "余白" entry in the enlarged-image settings (default 10 px, capped at 200;
  0 reproduces the previous tight crop), plus a "追跡範囲" toggle that outlines
  the tracked range with a dashed box. The tracked bounding box fits the fiber
  exactly, so until now both fiber ends sat on the frame and the enlarged image
  could not show whether tracking stopped at a real end point or where the
  fiber crosses a neighbor — the distinction the isolated-fiber filter and
  fiber connection exist to handle. The margin is clipped at the image border,
  where it becomes asymmetric. This re-crops the same calibrated image for
  display only: `Fiber.fiber_image` and the bounding-box-relative
  `xtrack`/`ytrack` that `lib/` measures from are unchanged, so **no measured
  value moves** and exported CSV statistics are unaffected. Only the exported
  enlarged-image PNG changes, and setting the margin to 0 restores its previous
  framing.

- A "孤立ファイバーのみ" filter in GUI04 that restricts the fiber table, the
  AFM overview, and the CSV export to fibers touching no other fiber anywhere
  along their path (`lib.measure.isolated_fiber_flags`, exported alongside
  `BRANCH_TOUCH_RADIUS_PX`). A fiber cut where it crosses another one has a
  *truncated* length, not a short one, so mixing those fragments into the
  population biases length statistics low. The filter selects among the fibers
  already measured and triggers no reanalysis, and it is off by default, so
  fiber counts stay comparable with earlier versions. It is mutually exclusive
  with fiber connection — turning one on turns the other off — because
  connection joins an isolated fiber to the network and it then stops being
  isolated: on the bundled tunicate CNF scan the isolated count drops from 2 to
  1 when connection is enabled. In a dense network most fibers reach a
  crossing, so a small retained count is expected rather than a detection
  failure. Note that the filter tests fiber topology, not whether an object is
  a fiber — a scan-line artifact touches nothing and passes it; use GUI01's
  stripe-noise screening for that.

- Analyzing only part of a scan's scan lines, so feedback-glitch bands can be
  excluded instead of poisoning the whole image. GUI01 gains a "走査線範囲"
  column (one input expands into one entry per range), a "縞ノイズで分割"
  button that fills it from the stripe-noise screening, and a "分割を解除"
  button that collapses the entries back (asking whether to delete the
  outputs the split produced, since keeping them means the entries return
  when the folder is reopened); `cli.py process` gains
  `--rows START-STOP[,...]`; `lib.pipeline.process_file` gains `row_range`.
  Each range is analyzed as its own image and written to
  `<input_stem>_r<start>-<stop>.b2z`, with the range recorded in the bundle's
  `source_region` metadata and restored from the output names when the folder
  is reopened. The recorded Y scan size is scaled so the stored pixel size is
  identical to the uncropped run's on both axes — a fiber measures the same
  whether or not the scan was cropped. **Results are unchanged when no range is
  given**, which is the default; `BUNDLE_FORMAT_VERSION` is unchanged because
  no array key, shape, or unit changed.

- A stripe-noise screening in GUI01 (`lib/stripe_noise.py`) that reports
  feedback glitches before a scan is analyzed. A lost feedback loop displaces
  whole scan lines, and because several analysis steps take a threshold from a
  statistic over the *whole* image, one glitch band rescales the analysis
  everywhere — on a bundled 10 µm scan the ridge-recovery hysteresis seed
  landed above the maximum response of every fiber in the clean part of the
  image, so nothing was recovered there at all. A new "縞ノイズ率" column shows
  the percentage of affected scan lines per file, flagged cells are tinted, the
  glitch-free scan-line ranges are listed in the log, and the affected lines
  are shaded on the Original preview panel. The step threshold is in the
  settings dialog under "縞ノイズの判定". **Analysis results are unchanged**:
  the screening is read-only, no pipeline stage reads it, and nothing it
  computes is written to the `.b2z` bundle.

- An optional ridge-recovery step in binarization (`ProcParams.ridge_recovery`,
  off by default) that adds fibers the height thresholding missed entirely.
  A multi-scale ridge filter runs on the calibrated image, and the material it
  finds outside the existing mask is kept when a segment is at least
  `ridge_min_length_nm` long; the searched fiber half-width range is set in
  nanometres (`ridge_min_width_nm`, `ridge_max_width_nm`) and converted per
  image, so one setting means the same physical structure at any scan
  resolution. Recovery only ever adds to the mask and needs a known scan size;
  it is skipped when the pixel size cannot be resolved. **Results are
  unchanged while it stays off**, which is the default. On a 10 µm scan at
  9.78 nm/px it recovered 391 segments the previous pipeline dropped, while
  adding nothing to four of the other five test datasets.

- Commit- and push-time safety checks (`.githooks/pre-commit`,
  `.githooks/pre-push`, `scripts/check_sensitive.py`) that scan staged diffs
  and outgoing commits for credentials, e-mail addresses, machine-local
  absolute paths, and a locally defined block list before anything is
  published; enable once per clone with `git config core.hooksPath .githooks`
  (see CONTRIBUTING.md).
- A commit-time changelog check (`scripts/check_changelog.py`, run from
  `.githooks/pre-commit`) that blocks a change to the strict-regression
  goldens — that is, a change to the numbers the pipeline produces — unless the
  same commit records it under `## [Unreleased]` here.

### Changed

- `measure.skeleton_height_values` now walks the traced fibers instead of
  reading the calibrated image at every nonzero skeleton pixel, so GUI03's
  `height`/`pixel` combination and `cli.py heights` honor manual exclusions and
  saved connection settings. Neither can be expressed on the skeleton mask: an
  exclusion names an object, and reconnection adds interpolated bridge pixels
  that exist in no mask. **The pooled height distribution changes from this
  version even with no curation applied**, because tracing drops the
  branch-point neighborhoods the mask still contained — on two real scans the
  point count fell by 2.0% and 4.4%, and those pixels sit at the crossings,
  where the height is not one fiber's. The `pixel` unit is now the unweighted
  counterpart of the `length` unit over the same population.

  Bundles with no recorded scan size are still measurable for this quantity:
  heights do not depend on the pixel size, and neither do the connector's gates
  or kink detection, so such a bundle is traced with a placeholder scale.

- GUI04's "孤立ファイバーのみ" checkbox is now a "非孤立を除外" button, and the
  fibers it rejects are recorded as ordinary manual exclusions (with the note
  `not isolated`) instead of being hidden by a view filter. One press of
  "直前を取消" takes the whole batch back, "除外設定..." lists them with the
  reason, and "除外を保存" writes them to the sidecar like any other exclusion,
  so the population is now narrowed in one place instead of two.

  As a filter, the verdict was re-derived every time a view was drawn, which
  applied it to whatever list the views held. With the height filter also on,
  that list is the sub-segments `filter_fibers_by_height` cuts out of a fibril,
  whose ends are the filter's own cuts rather than the fiber's — so "was this
  measured over its whole length?" was being asked of objects for which it has
  no meaning. On the tunicate test scan the two filters together reported 26
  "isolated" objects out of 137 segments, 22 of them pieces of a fiber the
  height filter had cut apart and 2-15 track pixels long, against 1 of 61 for
  the fibers themselves. Taking the verdict once, on the fibers as traced,
  removes that case entirely, and it also makes "isolate first, then filter by
  height" possible — an order that mutually exclusive filters would have
  forbidden.

  Fiber connection and the isolated-fiber test are still incompatible, but the
  button now reports the precondition and leaves the checkbox alone instead of
  switching it off and re-analyzing on the user's behalf.

- The automatic heatmap display range (`lib.ui_tools.compute_auto_vrange`,
  used by GUI02 and GUI04) is now computed from robust statistics instead of
  the image minimum and maximum, so a single contamination spike no longer
  sets `vmax` far above the fibers and leaves the whole image dark, and a few
  negative noise pixels no longer drag `vmin` tens of sigma below the
  substrate and wash the image out. The lower bound comes from the background
  mode and a noise sigma estimated from the deviations below it; the upper
  bound is a percentile of the fiber pixels, taken over the bundle's skeleton
  when GUI02 or GUI04 has one and over the above-background pixels otherwise.
  Both bounds stay inside the data range, and the rule is tunable through the
  `AUTO_VRANGE_*` module constants and the matching keyword arguments. Only
  the display changes; no measured value is affected.

- The `inpaint` background method is renamed to `trendfill`, because it no
  longer inpaints: the mask is filled by subtracting a fitted second-order
  trend surface, propagating the nearest background pixel, smoothing, and
  restoring the trend. `_param.json` files and GUI01 startup settings written
  before the rename keep working — `"inpaint"` is translated to `"trendfill"`
  on load (`lib.bg_calibrator.canonical_bg_method`), accepted by
  `validate_params`, and normalized by `BGCalibrator`. Only the new name is
  offered in the GUI01 dropdown.

### Removed

- `lib.measure.all_pixel_height`. It was the body of `skeleton_height_values`
  before that collector switched to walking the traced fibers, and it has had
  no caller since. **It is not interchangeable with `skeleton_height_values`**:
  it samples every nonzero pixel of the skeleton mask, which includes the
  crossings that `imp_tools.remove_bp` clears before tracing. Measured on the
  two bundled scans it counted 161 of 7,975 and 25 of 1,789 pixels the traced
  population does not, and rendering those pixels over the calibrated height
  image put every one of them on a visible fiber crossing, where the height is
  two fibers stacked rather than one fiber's — their median height was 1.43x
  and 1.78x that of the pixels tracing keeps. Taking raw arrays, it also could
  not express a manual exclusion (which names an object) or a reconnection
  (whose bridge pixels exist in no mask), so calling it silently bypassed both
  sidecars. Use `skeleton_height_values`, and expect different numbers.

- `lib.gwy_io.is_gwy_path`, which had no caller and could not gain one where it
  mattered. `gwy_io` imports from `afm_io`, so `afm_io` cannot import `gwy_io`
  at module level, and `afm_io` / `pipeline` deliberately test the extension
  *before* their lazy `from . import gwy_io` so a text-only workflow never
  loads the module. A predicate living in `gwy_io` is therefore unreachable
  from the three places that test for a `.gwy` path; leaving it invited an
  edit that would have introduced a circular import. Test inline with
  `os.path.splitext(path)[1].lower() == ".gwy"`.

- The `spline2d` background-estimation method. On every test image it left the
  largest background residual of the four methods — 1.3 to 6.1 nm peak-to-peak
  across the scan-line profile, against 0.02 to 0.4 nm for `trendfill` and 0.2
  to 0.8 nm for `tophat` — which shows up as heavy horizontal banding in the
  calibrated image. The cause was its smoothing factor: `spline2d_smoothing`
  defaulted to `None`, which hands SciPy's `SmoothBivariateSpline` the
  heuristic `s = <number of fit points>`. That heuristic assumes the data has
  unit standard deviation, so for AFM heights in nm it stops fitting as soon as
  the residual reaches 1 nm RMS — on a 1023x1023 scan the resulting surface had
  one interior knot along y and none along x, i.e. it subtracted a plane and
  nothing else. Neither GUI-exposed parameter could correct this
  (`spline2d_subsample` cancels out of the criterion, and `spline2d_degree`
  only raises the order of that single patch), and `spline2d_smoothing` itself
  was deliberately hidden from the GUI. Setting it to a statistically
  appropriate value merely matched `trendfill` at roughly 20x the runtime, and
  slightly below that value the fit diverged by six orders of magnitude behind
  a FITPACK warning the code did not check. Use `trendfill`, or `spline1d` for
  line-noise-dominated scans. **Results change from this version for anyone who
  used `bg_method="spline2d"`**: a stored `_param.json` selecting it now stops
  with an explanation rather than silently running a different method, since
  substituting one would change the numbers that file reproduces. The
  `spline2d_degree`, `spline2d_subsample`, and `spline2d_smoothing` fields are
  gone from `ProcParams`; an older parameter file carrying them still loads,
  with those keys reported as unknown. Output for `trendfill`, `tophat`, and
  `spline1d` is bit-identical to before.

### Fixed

- An exclusion sidecar whose `version` is newer than this release now raises
  instead of being read by this version's rules. `lib.connect_selection`
  already refused a newer connection file; `lib.fiber_selection` wrote the
  version key and never read it back, and the asymmetry was undocumented, so a
  maintainer could not tell whether it was deliberate. A later version could
  give an entry a meaning beyond "exclude the fiber through this pixel", and
  applying it as a plain point exclusion would measure a population the user
  never chose. No file in existence triggers this: the key has been written
  since the sidecar was introduced. A file with no `version` key still reads as
  the current version, so a hand-written sidecar keeps loading.

- A fiber crossing another one on the first analyzed scan line or in the first
  analyzed column is no longer dropped. `imp_tools.remove_bp` cuts the skeleton
  at each branch point by clearing a 3x3 neighborhood around it, but at row 0
  or column 0 the neighborhood's lower bound went negative, which NumPy reads
  as a position counted from the far edge, so the slice covered nothing and the
  junction survived. `tracking` then saw a connected component with more than
  two endpoints and `FiberTrackingImage` skipped it, losing every fiber in that
  component rather than the crossing alone. **Results change from this version
  for any image with a crossing on its first row or column**; neither bundled
  test scan has one, so the recorded regression values are unchanged.

- GUI04 builds its manual-connection candidate cache in one pass over the
  fiber population instead of one pass per fiber. The end geometry and the
  per-fiber median heights describe the whole population, so the old form
  rebuilt both once per fiber: 0.55 s for 60 fibers on the Tk main thread,
  growing as the square of the population. `lib.fiber_connector` gained
  `connection_candidates_by_index` for it, which reports exactly what
  `connection_candidates` reports per fiber. No measured quantity changes.

- GUI04's "孤立ファイバーのみ" filter now also rejects a fiber the reconnection
  logic can find a partner for, using the thresholds set under "連結設定...".
  The branch-point test misses exactly the case this catches: an end whose
  nearest crossing sits just outside the 2 px touch radius while the connector
  plainly sees the fiber continue past the gap. `lib.fiber_connector` gained
  `connection_candidate_flags` for it, and `isolated_fiber_flags` gained a
  `connect_params` argument. On two test scans the filter's output drops from
  2 to 1 and from 9 to 7 fibers.

  It is used **only in conjunction with the other two tests**. Alone it is far
  looser — 51 of 61 and 110 of 136 fibers on those scans — because "no partner
  found" conflates "this fiber is complete" with "the connector could not tell
  what the continuation was", and the second case is common in a dense tangle.

  The test is a standalone predicate over the original fragments, not a record
  of what `connect_fiber_fragments` did: that function consumes fragments as it
  grows, so which joins happen depends on the order fragments are visited, and
  a predicate used to judge a fiber has to be independent of it. Against what
  the connector actually joined, the predicate agreed on 145 of the 146
  fragments it extended.

- GUI04's "孤立ファイバーのみ" filter now also rejects a fiber whose track
  reaches the outermost row or column of the image. Such a fiber continues
  outside the scan, so what was measured is the part that happened to fall
  inside the frame, not the fiber — exactly what the filter exists to keep out
  of the length statistics. The branch-point test could not catch it on its
  own, because there are no branch points beyond the frame, which made a fiber
  running off the edge look *more* isolated rather than less. On two test
  scans the filter's output drops from 3 to 2 and from 13 to 9 fibers.

  The frame is the outermost row and column with no margin: measured on those
  scans, the count of fibers reaching it was identical for margins of 0 through
  5 pixels, so a fiber that leaves the scan reaches the very edge and a wider
  margin would only start rejecting fibers that merely come close.

  `isolated_fiber_flags` keeps its name and signature. Only GUI04 calls it, so
  `cli.py` and GUI03 are unaffected except through a GUI04 CSV.

- Re-analyzing the loaded dataset no longer discards its unsaved exclusions.
  Turning fiber connection on, changing the scale, or editing the connection
  parameters all re-analyze the dataset that is staying loaded, but they went
  through the dataset-switch path, which asks whether to save the exclusions
  before replacing them and discards them on "no". A user who had curated a
  scan and then pressed "ファイバー連結" was asked to save or lose the work,
  and lost it on "no" — the connection then ran over every fragment, including
  the ones just rejected.

  A re-analysis is not a dataset switch: the dataset stays loaded and its
  exclusions stay with it, so `_reload_current_file` no longer routes through
  `_on_file_select`, carries the in-memory set into the analysis, and leaves
  its grouping and unsaved flag alone. The sidecar is read only when actually
  switching datasets.

- Manual fiber exclusions are applied to the traced fragments **before** fiber
  connection instead of to the connected fibrils afterwards. **Results change
  from this version whenever exclusions and fiber connection are used
  together**, so a curated population measured with connection on is not
  identical to 1.0.0. Nothing changes when either feature is used alone, and
  `cli.py measure` and GUI03 never connect, so their numbers are unaffected
  except through a GUI04 CSV.

  Excluding one object used to delete others. An exclusion is stored as an
  anchor pixel and was applied after connection, so once the connector had
  joined a discarded speck of debris onto a real fiber, the anchor matched the
  merged fibril and the real fiber went with it. On a test scan, excluding five
  debris fragments discarded close to four times their combined contour length.
  Curation is exactly the judgement that an object is not a fiber, so the
  connector must not see it at all: `lib.measure.curate_fibers` now owns that
  order, and `measure_bundle` takes an `exclude_anchors` argument. The height
  filter deliberately keeps the opposite order — connect, then filter — because
  it selects a height band inside a fibril, which only means something once the
  fibril is whole.

  Excluding a connected fibril in GUI04 now records one anchor per constituent
  fragment (`lib.fiber_selection.constituent_anchors`). A fibril's own midpoint
  lies on only one of the fragments it was built from, so a single anchor
  removed that fragment and let the others reconnect into a shorter fibril:
  the rejected object partly returned, and no longer matched its own anchor.
  "直前を取消" now takes back one exclusion click rather than one record, so a
  fibril excluded in one press is restored in one press. That grouping is a
  within-session convenience — the sidecar stores no grouping, so a set
  restored from disk steps back one record at a time.

  `MeasureResult` gained a `fragments` field holding the traced fragments
  before curation, so GUI04 rebuilds the population after an exclusion change
  without tracing the bundle again; only the connector re-runs, in a worker
  thread with the existing progress bar.

- GUI03's worker thread now stops when it cannot build the histogram bin
  edges, instead of reporting the failure and then continuing into the loop
  that needs them. It reported the error to the user either way, so the
  `UnboundLocalError` that followed only reached stderr — where a windowed or
  frozen build shows it to nobody. The range entries enforce only min < max
  and step > 0, so a wide range with a fine step (min=0, max=1e12, step=1e-6)
  reaches the handler through `np.arange`'s `MemoryError`.

- The traced centerline no longer makes a U-turn at a fiber tip where
  segmentation admitted a low, widened "skirt" of near-background pixels.
  Thinning follows the mask's medial axis into such a skirt and curls back
  along its periphery, leaving a junction-free hook at the end of an otherwise
  straight fiber — on the bundled higher-plant scan, fiber #0 carried an
  8-pixel hook running at 19–42% of the fiber's body height, which faked two
  kinks (119°, 104°) and inflated the length by 14 nm. No existing cleanup
  could see it: branch pruning needs a branch point, spur pruning needs a
  junction, and loop collapsing needs an enclosed hole. A new
  `lib.skeletonizer.prune_terminal_hooks` pass recognizes a direction reversal
  within 12 px of an endpoint and trims only pixels whose calibrated height is
  below half the adjacent body's median — a genuinely bent fiber end keeps its
  fiber-level height and is never cut (verified on every flagged end in the
  bundled scans: real bends and junction wiggles sit at 55–113% of body
  height). The pass runs only in the preprocessing pipeline, so the stored
  bundle remains the single source of truth: a `.b2z` analyzed before this
  version still contains the hook and must be reprocessed (GUI01 or
  `cli.py process`) to receive the fix — GUI04 deliberately does not repair
  it at load time, because a viewer silently changing stored results would
  break the correspondence between a bundle and the numbers it reproduces.
  Kink detection additionally requires both arms of a candidate bend to span
  at least the decomposition scale (`threshold_distance`): the track endpoints
  are decomposition vertices by construction, so a terminal arm could shrink
  to 1–2 px and report an angle with no tangent support — across the bundled
  scans this drops exactly one kink, the artifact above. **Measured lengths,
  kink counts, and kink angles change from this version** for scans whose
  skeletons carried such hooks; results are not bit-identical to 1.0.0.
- `.b2z` bundles can now be written and read under paths containing non-ASCII
  characters, such as a Japanese folder or file name on Japanese Windows.
  blosc2 encodes the path to UTF-8 and hands the bytes to the C-Blosc2
  library, which opens files through the narrow CRT `fopen()`; on Windows that
  call decodes them with the process ANSI code page, so any non-ASCII
  character broke the open. Analysis ran to completion and then failed at the
  save step with "Could not create the Schunk", while every reader failed with
  "blosc2_schunk_open_offset(...) returned NULL" — and because the analyzed
  state check treats a read failure as "keys missing", GUI01 showed an
  analyzed input as unanalyzed and GUI04 silently omitted such bundles from
  its folder list. `lib/blosc2_io.py` now stages the blosc2 side of the work
  through an ASCII scratch directory: writes go through an ASCII working
  directory (the `.b2z` zip itself is written by Python), and reads open the
  bundle through an ASCII hard link, falling back to a copy across volumes.
  Paths that are already ASCII are untouched, and the analysis output is
  unchanged either way. Set `AFM_BLOSC2_SCRATCH_DIR` if none of the default
  scratch locations (`%TEMP%`, `%PUBLIC%`, `%SystemRoot%\Temp`,
  `%ProgramData%`) is usable. Reproduced identically on blosc2 4.7.0, 4.8.1,
  and 4.11.0, so upgrading blosc2 is not an alternative.
- GUI01's settings dialog no longer truncates its parameter descriptions. The
  description labels had no wrap length, so any sentence wider than the row cut
  off at the frame edge with no ellipsis and no tooltip to recover it from.
  Translations are the longer ones: 13 of the 28 English parameter rows and two
  of the four English background-method descriptions were losing their tails,
  including the `trendfill` note that it was called `inpaint` in 1.0.0. The
  labels now wrap to the width their row grants them.
- `spline1d` no longer paints horizontal stripes that are absent from the raw
  scan. **Measured lengths, heights, and fiber counts change from this
  version** for `bg_method="spline1d"`; `trendfill`, `tophat`, and `spline2d`
  are unaffected. Past the first and last background pixel of an interpolation
  line there is background data on one side only, yet those runs were still
  given a *shape* extrapolated from that single line: a slope through its two
  nearest samples. The slope was therefore pixel-to-pixel noise, the resulting
  ramp grew with the run length, and because every line was extrapolated
  independently each one painted its own band - with `spline1d_axis="x"`, a
  horizontal one. On a 1024x1024 scan, 487 of 1023 rows began inside a masked
  run (median 13 px, up to 315 px) and the injected error reached 4.6 nm at the
  median and 108 nm at worst, against a 0.3 nm `global_threshold`, so the
  stripes binarized as false fibers. The whole fill now runs on a detrended
  copy with the second-order trend restored afterwards, as `trendfill` already
  did, so no filler has to reproduce the 0.23-0.34 nm/px sample tilt; and the
  end runs hold the mean level of that line's nearest `savgol_window`
  background samples instead of extrapolating a shape. After detrending, the
  quantity that is still specific to a line is essentially its scan-line
  offset, which is constant along the line, so holding a level estimates it
  without extrapolating a slope, and averaging over a window keeps pixel noise
  out of that level. Measured against a known background on four scans, with
  the fiber geometry taken from the real data so the end-run statistics are
  realistic, the RMS background error over the end-run pixels falls from
  2.5-4.4 nm to 0.3-1.2 nm and the worst-case error from 15-30 nm to 2-4 nm.
  Re-run GUI01 or `cli.py process` to refresh existing `.b2z` bundles.
- The default background method no longer produces a false fiber running
  parallel to a real one on tilted scans. **Measured lengths, heights, and
  fiber counts change from this version**, so results with
  `bg_method="trendfill"` (formerly `"inpaint"`) are not bit-identical to
  1.0.0; `spline1d` and `spline2d` are unaffected. The mask holes were filled with OpenCV
  Navier-Stokes inpainting, a boundary-propagation scheme meant for thin
  scratches: with `inpaintRadius=3` it extended each side of a hole inward as a
  flat plateau and met in a step of up to ±4 nm across a 21-px hole, because a
  raw scan drops 7-9 nm of sample tilt across one fiber width while the fiber is
  only about 10 nm tall. Since `savgol_polyorder <= 1` makes the Savitzky-Golay
  pass a plain moving average along X, that step was averaged into the
  background estimate of every genuine background pixel within half a window,
  leaving a trough on the uphill side and a +0.76 nm ridge on the downhill side
  — above the 0.3 nm `global_threshold`, so it binarized as a second fiber. The
  hole filling now runs on a detrended copy of the image: a second-order surface
  is fitted to the background-candidate pixels and subtracted, holes are filled
  from the nearest background pixel, and the surface is restored after
  smoothing. The residual halo on the affected scans falls from -0.82/+0.76 nm
  to -0.14/+0.17 nm, both below the binarization threshold. On synthetic scans
  with a known 8.0 nm fiber height the recovered height error improves from
  +0.044 nm to -0.004 nm under a linear tilt and from -0.138 nm to -0.012 nm
  under a quadratic bowl, and an untilted image is unchanged, since the
  correction scales with the trend it removes. Re-run GUI01 or `cli.py process`
  to refresh existing `.b2z` bundles.
- `tophat` no longer segments the scan border as a fiber on tilted scans.
  **Measured lengths, heights, and fiber counts change from this version** for
  `bg_method="tophat"` as well. Morphological opening reproduces a plane in the
  image interior but not within one structuring-element radius of the border,
  where erosion takes its minimum from a clipped neighborhood that dilation
  cannot restore; on a 0.34 nm/px ramp with the default 25-px element that left
  a band about 4 nm high down the uphill edge, far above the 0.3 nm
  binarization threshold. The opening now runs on a detrended copy and the
  trend is restored after smoothing, which drops one affected scan from 7
  binarized components (17,716 px) to 3 (9,459 px), matching what the
  interpolating methods find on the same image.
- Skeleton traces no longer bend away from the fiber centerline at the ends of
  fibers that leave the field of view. Thinning treated everything outside the
  image array as background, so a fiber crossing the scan border became a shape
  cut flat by the edge, and the medial axis of that truncated end turned toward
  the nearer corner of the cut. Thinning now runs on a border-replicated copy
  of the mask (`thin_ignoring_image_border` in `lib/skeletonizer.py`). Measured
  against the distance transform of the border-replicated mask — the definition
  of how deep inside the fiber a pixel lies — the mean depth of skeleton pixels
  within 12 px of the border rises from 3.4-3.6 px to 4.0-4.3 px on the bundled
  scans, matching the 3.9-4.5 px seen away from the border. The pixels this
  drops sat 2.6-2.7 px deep, that is, on the edge of the fiber mask.
  Skeleton pixels away from the border are unchanged, and a per-component
  fallback keeps the previous result for any mask blob that lies along the
  border rather than crossing it, so no fiber is lost to the correction.
  Preprocessing outputs (`skeletonized`, `bp`, `ep`, `kp`, `dp`, `ka`) therefore
  change for fibers that touch the scan border; `calibrated` and `binarized` are
  unaffected. Re-run GUI01 or `cli.py process` to refresh existing `.b2z`
  bundles.
- Branch pruning no longer deletes the tip of a fiber that merely continues
  past its local search window. `Skeletonizer.track_branches` traced each
  candidate arm inside a `2 * branch_length` crop, so once the walk reached the
  crop edge the neighborhood read as empty, the "dead end" rule fired, and up
  to `branch_length` pixels were removed from a real fiber — with no height
  gate, so it applied to fibers far above `bp_height`. The walk now covers the
  whole image with explicit bounds checks. Each walk also carries its own
  visited set instead of blanking pixels in one shared working image, so the
  result no longer depends on the order endpoints happen to be processed in.
  Across the bundled scans and all four `bg_method` values this only restores
  pixels (0 to 211 per image) that were previously over-deleted; it removes
  nothing new.
- Feature overlays in GUI01 are no longer mirrored vertically **when the scale
  display is enabled**. Endpoint, branch-point, kink and decomposition markers
  were placed by scaling pixel indices with `scale / (n - 1)`, but `imshow`
  draws row 0 at the top of an `extent` whose y axis runs upward, so the
  markers were reflected about the image center. With the scale display off —
  the default — panels are drawn in pixel coordinates and the overlay was
  already correct, which is why this went unnoticed: it needed both a
  non-default overlay mode and the scale display switched on. Measured on the
  bundled tunicate scan, none of the drawn endpoint markers fell on a skeleton
  pixel with the scale display on; now all of them do, in both display modes.
  Both the 2x2 preview and the enlarged single-file view are corrected.
- Overlays now sit at pixel centers rather than half a pixel up and to the
  left. `imshow` spreads an image of `w` columns across the extent, so the
  center of column `c` is at `(c + 0.5) * scale / w`; GUI01, GUI02 and GUI04
  all placed overlay geometry at the pixel's upper-left corner instead. In
  GUI04 this shifted the fiber track, kink markers and the color-coded fiber
  scatter by half a pixel against the height image.
- GUI02 height profiles are now sampled from the pixel that was clicked. The
  micrometer-to-index conversion omitted the same half-pixel term, so
  `profile_line` read half a pixel down and to the right of the marked points.
  **Extracted profile values change from this version.** The sampling-width
  band drawn on the heatmap is unchanged on screen — it always followed the
  marked points — but it now agrees with the pixels actually sampled, which it
  previously missed by that same half pixel.
- `run_venv.bat` now checks the Python version before building the `.venv`, and
  both launchers point at the download page when no supported Python is found.
  The Windows launcher only tested that the `py` launcher answered at all, so a
  machine with Python 3.9 passed the check, created a `.venv`, and then failed
  inside pip with a `requires-python` message that never mentioned Python's
  version; a machine with `python.exe` on PATH but no `py` launcher was told to
  install Python it already had. The launcher now takes the first of `py -3` and
  `python` that satisfies the `>=3.10` floor from `pyproject.toml` — skipping
  the Windows App Execution Alias stub, which opens the Microsoft Store instead
  of running Python — and otherwise reports the version it found, or that it
  found none, followed by <https://www.python.org/downloads/>. `run_venv.sh`
  already enforced the floor and now reports the rejected version and suggests
  the distribution package manager on Linux, with python.org as the fallback.
- The `run_conda` launchers point at the conda installers when conda is not
  found, instead of only naming Anaconda/Miniconda. They need no Python check:
  `conda create` installs its own Python into the prefix, so conda itself is
  the only prerequisite these launchers can be missing.

### Known issues

- Every coordinate the software reports is one pixel from where it is in the
  input file. Background calibration computes its gradients as
  `image[:, 1:] - image[:, :-1]`, which loses one column and one row, and
  crops its output to `original[1:, 1:]` so the shapes match
  (`lib/bg_calibrator.py`). The calibrated image is therefore one pixel
  smaller than the input on each axis, and pixel `(i, j)` of it is pixel
  `(i + 1, j + 1)` of the raw scan: phase correlation puts the displacement at
  exactly `(1.00, 1.00)` px on both bundled 1024 px scans.

  Everything downstream is derived from the calibrated image, so the offset is
  internally consistent and lengths, heights, angles and every comparison
  between fibers are unaffected. What it does reach is any position read
  against the original scan — a fiber's coordinates in a GUI or an exported
  CSV, a kink's position, and the anchor pixels the exclusion and connection
  sidecars store. One pixel is 2.0 nm on the bundled 2 um scans and 4.9 nm on
  the 5 um one.

  It also reaches the pixel size, which `lib/pipeline.py` obtains by dividing
  the recorded scan size by the width of the *cropped* image. Whichever
  convention an instrument uses for what its recorded scan size spans, the
  crop changes that divisor by one, so the pixel size differs by one part in
  the image width — about 0.1 % on a 1024 px scan — from what the same
  formula would give on the uncropped image, and every length scales with it.

  Fixing this changes every recorded coordinate and every length, so it is
  recorded here rather than changed quietly.

- A bend spread along a fiber can still be reported as a kink. The
  excess-turning rule subtracts the curvature the fiber carries on the flanks
  of a bend, which reduced such reports but did not remove them: on the
  synthetic arcs and meanders built by `tests/synthetic_fibers.py` (2 nm
  pixels), which have no tangent discontinuity anywhere, it reports 12 kinks
  where the earlier polyline rule reported 31.

## [1.0.0] - 2026-07-08

Initial public release, prepared for subsequent archival on Zenodo and
submission to the Journal of Open Source Software (JOSS).

### Added

- tkinter plugin launcher (`Main.py`) with four interactive tools: Image
  Preprocessor (GUI01), Plot Profiler (GUI02), Fiber Height Histogram (GUI03),
  and Fiber Tracker (GUI04).
- GUI-independent preprocessing pipeline (`lib/pipeline.py`) shared by GUI01 and
  the CLI, covering background calibration, segmentation, skeletonization, and
  kink detection.
- AFM input through auto-detected text/CSV layouts and native, multi-channel
  Gwyddion `.gwy` files with topography-channel auto-selection.
- Command-line interface (`cli.py`) with `process`, `validate`, `measure`,
  `heights`, `export`, and `show-params` subcommands.
- Single-bundle output format (`.b2z`) with an executable, versioned schema
  (`lib/bundle_schema.py`) validated at write and load time, alongside a
  per-input parameter JSON file and spatial-calibration metadata.
- GUI-independent fiber measurement (`lib/measure.py`) shared by GUI03, GUI04,
  and the CLI, so GUI and CLI statistics are identical.
- Background calibration with four interchangeable methods: `inpaint`, `tophat`,
  `spline1d`, and `spline2d`.
- Localization through gettext, with English, Japanese, and Chinese catalogs.
- Editable install via `pyproject.toml`, a loose `requirements.txt`, and a
  test-verified `requirements.lock.txt`.
- Continuous integration (`.github/workflows/test.yml`) running Ruff lint,
  `check.py --verify`, and the pytest suite on Windows and Linux across two
  Python versions.
- Project documentation: `README.md` / `README.ja.md`, `CONTRIBUTING.md`,
  `SUPPORT.md`, maintainer notes, docstring templates, and a JOSS paper
  (`paper.md`).

[Unreleased]: https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer/compare/v2.0.1...HEAD
[2.0.1]: https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer/compare/v2.0.0...v2.0.1
[2.0.0]: https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer/compare/v1.0.0...v2.0.0
[1.0.0]: https://github.com/FibrousBiomaterials/AFM_Nanofiber_Analyzer/releases/tag/v1.0.0
