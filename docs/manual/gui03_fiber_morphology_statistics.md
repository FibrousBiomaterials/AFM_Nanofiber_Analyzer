# Fiber Morphology Statistics (GUI03)

Fiber Morphology Statistics compares the distribution of one fiber quantity
between groups of bundles. A group stands for one specimen, and the bundles in
it are aggregated together. What one sample is, how each statistic is computed
and which published method each test follows are explained in
[gui03_statistics.md](../gui03_statistics.md); the Details section
below describes every rule.

![Fiber Morphology Statistics with two groups: the height distributions of the
two groups with their summary statistics, and the calibrated image of the
selected bundle under the group list.](images/gui03.png)

## Registering bundles

Start **Fiber Morphology Statistics** from the launcher. **Open in GUI03** in
Image Preprocessor (GUI01) or Thumbnail Viewer (GUI05) opens it with the
bundles it hands over registered in the first group.

- **Add Group** adds a group; **Delete Group** removes the selected one, and
  **↑** / **↓** move it.
- **Add Files** adds bundles to the selected group (the dialog takes several
  files at once); **Delete Files** removes the selected files from the list and
  **Clear All** removes everything. The files themselves stay where they are.
- Right-click a group to **Rename** it or **Change Color**. A file row can be
  dragged onto another group, or moved with **Move to Group** in its
  right-click menu.
- Selecting a file row shows that bundle's calibrated height image under the
  list.

With **Apply exclusions** and **Apply connection** checked (the default), the
exclusions and connections saved in Fiber Tracker (GUI04) are applied, so the
fibers aggregated are the ones shown there. A bundle analyzed again in the Image
Preprocessor after they were saved is reported as failed to load instead of
being measured with them; open it in Fiber Tracker and save its curation again.

## Choosing what to compare

| Control | Choice |
|---|---|
| **Quantity** | `height`, `contour length`, `straightness`, `curvature` or `kink density`. |
| **Sample unit** | What one sample is: `pixel` (one skeleton pixel, for `height`), `fiber` (one fiber) or `image` (one scan). Only the units a quantity allows are offered. |
| **Plot** | `histogram`, `ECDF` or `box`. |
| **Curvature window (nm)** | The arc length over which `curvature` is measured; fibers shorter than it are left out, and the log says how many. |
| **Fibers at frame** | For `contour length`, how fibers reaching the edge of the scan are treated: `include`, `exclude`, `Miles-Lantuejoul` or `Kaplan-Meier`. |

**min**, **max** and **step** set the histogram range and bin width. **Y** sets
the vertical axis: `density`, `percent`, or **Hidden**, which plots the raw
counts without axis ticks. Samples outside the
range are reported in the log; the statistics always describe every sample.
**Display** draws the groups one under another (**Vertical Layout**) or on one
axes (**Overlay**), and **Show Statistics** writes the summary statistics into
the figure. **Fig. width**, **Fig. height** and the **Font Size** entries set
the figure.

## Creating the plot

Press **Create Plot**. **Stop** stops the measurement after the bundle being
measured; the figure and the statistics are then not updated. When the groups
change after a plot was made, a note beside the button says that it has to be
created again. **Save Image** saves the figure, and **Save Values** saves the
sampled values of each group as CSV files.

## Statistics and group comparison

![The Statistics window: the summary statistics of each group above, and below
them the comparison of the two groups with its notes.](images/gui03_stats.png)

**Statistics** opens a window of its own with two tables:

- the summary statistics of each group (median, interquartile range, mean,
  standard deviation, mode, and the numbers of samples, fibers and images),
  saved with **Save Statistics**;
- the comparison of every pair of groups (Mann-Whitney U as the primary test,
  Kolmogorov-Smirnov as a reference, and Cliff's delta as the effect size),
  saved with **Save comparison**.

The notes under the comparison say how to read it. The tests are run only at
the `fiber` and `image` units, and at `image` a group needs at least three
scans. Creating the plot again while the window is open refreshes it.

**Save Log** saves the log as a text file.

## Details

The quantity selector offers `height`, `contour length`, `straightness`,
`curvature`, and `kink density` (kinks per micrometer of contour). All of them but `height` per `pixel` come from the same per-fiber
measurement `cli.py measure` and the Fiber Tracker use. `height` per `pixel`
reads the skeleton pixels without tracing (see below), so it is the one
combination that works on a bundle with no recorded scan size; the rest need
the scan size to turn track steps into nanometers.

The log warns when one group pools bundles whose length floors differ, as
bundles of different resolution (the length of one pixel, nm/px) or analysis
settings do. Binarization
removes components shorter than `h_length` pixels in every direction and those
of `area_min` pixels or fewer, so the shortest fiber that remains grows with the
pixel size, and a coarse scan contains none of the short fibers a fine scan
keeps (`measure.length_floor_nm`; see
[Evaluation on particular data](../validation.md) §2.8). Such a group's
distribution mixes imaging conditions. No fiber is left out for it, and groups
are not compared for it, because each specimen may be imaged at the resolution
its fibers need. `height` per `pixel` measures no fiber length and is not
checked. Kinks are counted at the threshold each
bundle was analyzed with, and the log warns when the compared bundles differ;
to compare them on one rule, analyze them again at one `kinkangle_deg`.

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
the lines of each group whenever one is not the default and warns when the
compared bundles were analyzed on different lines; the between-group test
still runs. How each line is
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
shape, most of all on the skeleton track, whose steps are orthogonal or
diagonal only. How closely each window recovers the curvature of synthetic
arcs is in [Evaluation on particular data](../validation.md) §4.22.
Raising the window smooths the estimate but drops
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
because Mann-Whitney U and KS take no weights; at the `image` unit
each sample is the weighted median of one scan, an unweighted value,
so that unit is tested with the correction in place. The weights restore only
lengths that were seen: a length approaching the scan size fits inside the frame
at few orientations or none, so the distribution still reads short there. The
correction covers the frame only: a
fragment cut at a crossing is still counted as a whole fiber, and the log
reports how many of the remaining lengths are such lower bounds.

`Kaplan-Meier` also takes in the fibers cut at a crossing. It estimates the
distribution of fiber lengths from every fiber with an end of its own
(`afm_nanofiber_analyzer.measure.kaplan_meier_length_weights`): a fiber whose two ends are both its
own — neither cut at a crossing nor on the frame — is a length seen whole, one
with a single end of its own is known only to be at least as long as measured
and enters as a censored observation, and one with neither is not used. The
figure shows the fibers seen whole, weighted by the estimate, and the log says
how many fibers of each kind there were and what share of the distribution lies
beyond the longest fiber seen whole, where it cannot be estimated. On straight
segments scattered at random and cut at crossings and at the scan border, the
estimate recovered the quartiles and the 90th percentile of the true length
distribution within 2 %, while the fibers seen whole alone read up to 30 % short
([Evaluation on particular data](../validation.md) §6.3). The estimate assumes
that where a fiber is cut does not depend on its length; in that simulation the
segments were spread evenly over a region larger than the scan and the
crossings fell along each segment at random. It is computed per group
and offered for the `fiber` unit only, because the median of one scan
can itself lie beyond what was seen whole. The part of the distribution
beyond the longest fiber seen whole is never filled in. A median or quartile
that falls there is shown, instead of a number, as
"> the longest fiber seen whole". The log and the statistics CSV also give a
95 % interval for each quartile from resampling the fibers,
which covers the sampling of the fibers as well. The mean, standard deviation
and mode are left blank because they depend on the unplaced part, the
histogram bars and the ECDF fall short of one by its share, and the figure
states the share.

A separate aggregation-unit selector decides what counts as one sample:
`pixel` (one skeleton pixel), `fiber` (one fiber, using
the median within that fiber for height), or `image` (one scan). An `image` sample
pools the fibers of that scan: the median of their values, and its total kink
count divided by the total judged length for `kink density`. Kink density is
offered at `image` only: one fiber's density takes the values 0, 1/L, 2/L... of
its judged length L, so a per-fiber distribution is shaped by the fragment
lengths rather than by the fibers, and the rate a specimen has is the pooled
kinks over the pooled judged length, with the scan as the replicate. It is
pooled rather than taken as a median of per-fiber densities, because when more
than half of an image's fibers carry no kink that median is 0 whatever the
others do. GUI03 does not compare kink angles; the Fiber Tracker shows each
fiber's kinks and the fiber CSV exports their angles. This distinction
is reported, not just applied: pooled skeleton pixels are not independent
observations — a long fiber contributes more pixels than a short one — so
the statistics table and the figure annotation give the sample count broken
down into samples, fibers, and images.

`height` per `pixel` reads the calibrated image at the skeleton pixels without
tracing fibers, so it is the one combination that works on a bundle with no
recorded scan size. It leaves out the pixels where fibers cross or branch: the
3×3 square cleared around each branch point, and the skeleton closer to it than
one apparent width (the median the analysis recorded), where the other fiber's
skirt still raises the height. Every pixel counts once, so a scan sampled at a
finer pixel size contributes more pixels per micrometer of fiber; the log warns
when one group pools bundles of different pixel sizes.

The plot selector offers `histogram`, `ECDF`, and `box`. The ECDF places every
group on one axes without a bin width to choose, so a difference cannot be made
to appear or disappear by rebinning; the box summarises each group from the same
quartiles the table reports, weighted ones included, which Matplotlib's own
boxplot cannot compute.

The statistics table and the comparison table are shown in a separate window,
opened with the "Statistics" button to the right of "Save Values". Creating the
plot again while the window is open refreshes its contents, and the
statistics and the comparison are saved from that window.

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
one scan size. The tests are offered only for the `fiber`
and `image` units: skeleton pixels and
several kinks from one fiber are not independent observations, so a p-value
over them would measure how finely the images were sampled rather than whether
the specimens differ. The two testable units differ in what they count as
independent. `fiber` counts the fibers of one image as independent samples, so
its p-value shrinks with the number of fibers, and a note under the table
says so. `image` takes one sample per scan, so the comparison allows for the
difference between places on a specimen; a group then needs at least three scans to be
tested. Three is the fewest at which a p-value is computed, not the fewest at
which one can be significant: two groups of three scans that do not overlap
at all and hold no equal values give p = 0.10, and two groups of four give
p = 0.029. A note under the
table names every pair too small to reach p < 0.05. For `kink density`, kinks
judged at different thresholds are different definitions of a kink, so the log
warns when the compared bundles differ in it and the test still runs; entering
a kink threshold applies one to every bundle. The table shows each group's median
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
a single sample); a weighted one (`Miles-Lantuejoul` or
`Kaplan-Meier` per fiber) is divided by the total weight. The table heading and the `std definition`
column of the statistics CSV say which. Samples outside the plotted
range are reported in the log as a percentage rather than dropped silently;
the summary statistics always describe the whole sample. A group with fewer
than eight samples is flagged as one whose histogram shape cannot be read —
the normal situation for `image`, where a group holds as many
samples as it holds scans, and where the table's median and IQR are
the output to read.
