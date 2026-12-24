<style>
@media screen and (min-width: 76.25em) {
  /* remove the left nav sidebar on this page */
  .md-sidebar--primary {
    display: none !important;
  }

  /* lock the combined (Content + TOC) width and center the block */
  .md-main__inner {
    max-width: 50rem !important;
    margin-inline: auto !important;
  }

  /* keep the Table of Contents anchored on the right */
  .md-sidebar--secondary {
    display: block;
  }
}
</style>

# Design Rationale
!!!warning

    Work in progress.
    "Architecture Decision Records" (ADR)

    + https://codebase.helmholtz.cloud/hifis/software/education/hifis-workshops/foundations-of-research-software-publication/workshop-materials-data-pub
    + https://media.ccc.de/v/38c3-basics-of-software-publication#t=101


## <a id="sec:introduction"></a>1 Introduction

In this work, we develop a color formulation system for turbid paint media in order to calculate colorimetrically matching colorant combinations for a given target value in the form of color coordinates based on the two-constant Saunderson–Kubelka–Munk model.

Our approach has several advantages over the existing proprietary systems. As no directly comparable open-source implementation is available, our system not only closes specific gaps in the examined commercial offerings, including the ability to use custom paint measurement data and an adaptable compound metric for formulation ranking, but also documents a viable approach for the implementation of formulation systems by the metameric matching of color coordinates using turbid artist’s paints, that can be used as a reference point for further research.

We provide the necessary theoretical background in Chapter <a href="#sec:theory" data-reference-type="ref" data-reference="sec:theory">2</a>, including colorimetric specifications, optical modeling, computational optimization, and measurement equipment. In Chapter <a href="#sec:implementation" data-reference-type="ref" data-reference="sec:implementation">3</a> we describe the implementation as outlined in Fig. <a href="#fig:main" data-reference-type="ref" data-reference="fig:main">1.1</a>, which starts with the creation of paint patches consisting of various colorant concentrations with a tint. The spectral distribution of each patch is recorded with a spectrophotometer and used for the initial colorant characterization by applying the two-constant Saunderson–Kubelka–Munk model. The resulting parameters for each paint are optimized using additional measurements and summarized in a colorant dataset. The target values are extracted and an image outline for reproduction is generated from a reference image through image processing. In the color formulation step an optimization is used to find a combination of colorants that matches a colorimetric target value. All found solutions are ordered based on additional metrics, such as process variability, meaning the impact of expected weighing error during color reproduction. Finally, the system and its methods are evaluated by quantifying the error contributors, calculating the color difference between predicted formulation and the resulting paint patch for a selection of targets, as well as compare its performance to other color mixing system in Chapter <a href="#sec:evaluation" data-reference-type="ref" data-reference="sec:evaluation">4</a>.

### <a id="sec:historical-context"></a>Historical Context

Theories about the nature of colors appear since early recorded history in works on visual perception and natural philosophy. From Plato’s hypotheses of human color vision based on extramission, according to which the efflux of a *beam of sight* from the eye interacts with an object’s alleged particle flux emanation caused through object and (day-)light interaction, in order to elicit particle size modulated color sensation as both rays cross paths, over Ibn al-Haytham’s seminal work *Book of Optics* published in 1021 providing evidence in support of the contrary, the intromission approach where vision is thought to depend on the light entering the eye, to a burst of novel findings since the start of early modern history catalyzed by the Renaissance, the Enlightenment and the Scientific Revolution, it is clear that conceptions of color continue to evolve throughout history in a quest to unravel its elusive nature. Contemporary color science integrates various fields of research, from optics, metrology and information technology to human physiology and psychology, to give conclusive insights into the ultimately subjective sensation of color <a id="citeback-Pavlidis2021-1"></a>[\[1, pp. 1–20, 127–131\]](#ref-Pavlidis2021). From visual arts and culture to imaging and display technologies, the sense of sight permeates broad swaths of life and the color formulation software presented hereafter is consequently relevant to not just artists, conservators and educators in the fields of art and science, but more broadly applies to quality control in production engineering, imaging, printing and particularly in color reproduction tasks that need to bridge the gap between digital color representation and physical colorants.

<figure id="fig:main" data-latex-placement="H">
<img src="../assets/pandoc_tex_to_md/PaintMixerPackage_main_diagram-Usage_new.png" style="width:100.0%" alt="Fig. 1.1: Overview of the proposed color formulation system" />
<figcaption aria-hidden="true">Fig. 1.1: Overview of the proposed color formulation system</figcaption>
</figure>

## <a id="sec:theory"></a>2 Preliminaries

In this chapter we present the theoretical foundations required to solve color formulation problems including color specification, optical modeling of paint materials, the color measurement process, and computational optimization methods.

### <a id="sec:color-specification"></a>2.1 Color Specification

#### <a id="sec:human_vision"></a>2.1.1 Human Color Vision and Color Spaces

An object’s color is the sensation experienced by the observer’s visual system via the color stimulus, the measurable property of visible radiation gathered by the observer during the viewing experience <a id="citeback-Oleari2015-1"></a>[\[2, p. 1\]](#ref-Oleari2015).[^1]

<figure id="fig:eye">
<img src="../assets/pandoc_tex_to_md/cones.png" alt="Fig. 2.1: Approximate distribution of rods and cones within the eye (visual adapted from [3])" />
<figcaption aria-hidden="true">Fig. 2.1: Approximate distribution of rods and cones within the eye (visual adapted from <span class="citation" data-cites="Wandwell1995"><a id="citeback-Wandwell1995-1"></a><a href="#ref-Wandwell1995" role="doc-biblioref">[3]</a></span>)</figcaption>
</figure>

The human eye experiences this sensation via excitement of three types of cone cells on the retina, called long, medium and short, and processes these signals in the brain.[^2] As can be seen in Fig. <a href="#fig:eye" data-reference-type="ref" data-reference="fig:eye">2.1</a>, while the rods specialized for low-light vision are more evenly distributed, the cones are concentrated in the fovea centralis and not across the entire retina, the observer’s field of view can thus be characterized by only accounting for the response of a certain area on the retina around the fovea. This tristimulus colorimetry, relating cone cell stimulation to color sensation, is standardized by *The International Commission on Illumination* (CIE) norms, namely the CIE 1931 2° and CIE 1964 10° standard observer, pertaining to the respective field of view considered <a id="citeback-Oleari2015-2"></a>[\[2\]](#ref-Oleari2015).

The LMS tristimulus values are the integration over the product of the spectral power distribution (SPD) of the light that meets the eye $\Phi (\lambda)$, and the cones’ spectral sensitivity for a given visible wavelength $\lambda$ [^3] <a id="citeback-Billmeyer2019-2"></a>[\[4, p. 18\]](#ref-Billmeyer2019). From ($\ref{eq:lms}$) it is self-evident that two spectrally different reflectances could evoke a visually identical sensation, for selected combinations of illuminant and observer function. Termed metamerism, this phenomenon is fundamental to primary colors based color reproduction methods, like printing and display technology <a id="citeback-Billmeyer2019-3"></a>[\[4, p. 157\]](#ref-Billmeyer2019).

$$\begin{equation}
\label{eq:lms}
\begin{aligned}
L &= \int_\lambda \Phi (\lambda) \bar l (\lambda) d\lambda\\
M &= \int_\lambda \Phi (\lambda) \bar m (\lambda) d\lambda\\
S &= \int_\lambda \Phi (\lambda) \bar s (\lambda) d\lambda\\
\end{aligned}
\end{equation}$$

For objects without self-lumination, the incident light $\Phi (\lambda)$ is the product of its surface reflectance and the SPD of its illuminant. Various illuminants with a characteristic spectrum are defined by the CIE, most notably a class of daylight illuminants denoted D, followed by the correlated color temperature in kelvin (CCT) divided by 100 <a id="citeback-Oleari2015-3"></a>[\[2, p. 265\]](#ref-Oleari2015).[^4] While D65 is the CIE standard illuminant and a common white point for monitors, D50 is often used in visual art related viewing environments like galleries and light booths <a id="citeback-Schanda2007-1"></a>[\[5, p. 43\]](#ref-Schanda2007), <a id="citeback-cie2019_d65-1"></a>[\[6\]](#ref-cie2019_d65), <a id="citeback-cie2022_d50-1"></a>[\[7\]](#ref-cie2022_d50).

The LMS color model[^5] was predated by the CIE 1931 XYZ color system.[^6] Using vision psychophysics, color matching experiments were performed by human observers to determine the color matching functions (CMF) $\bar x(\lambda)$, $\bar y(\lambda)$ and $\bar z(\lambda)$, determining the CIE XYZ color space that encompasses all visible colors based on human vision <a id="citeback-Oleari2015-5"></a>[\[2, pp. 290–\]](#ref-Oleari2015). Since 1853, H. G. Grassmann is credited as originator of three empirical laws of additive color mixing, stating that a target color can be additively matched by combining three color stimuli. This remains accurate as long as the observation conditions are standardized. Using this idea, two experiments were conducted to find a color matching function by combining three matching stimuli (R, G, B) to a target stimulus along the visible spectrum. Because certain segments of the spectrum were only matchable when adding a matching stimulus to the target, the $\bar r(\lambda)$, $\bar g(\lambda)$ and $\bar b(\lambda)$ CMF included negative values. For simplicity, a transformation to imaginary matching stimuli was performed resulting in the non-negative CMF of the CIE 1931 XYZ system <a id="citeback-Schanda2007-2"></a>[\[5, pp. 27–35\]](#ref-Schanda2007), <a id="citeback-cie2019_cmf1931-1"></a>[\[8\]](#ref-cie2019_cmf1931). The conversion from the LMS to modern CIE 170-2 $X_F Y_F Z_F$ can be performed using ($\ref{eq:HPE}$) <a id="citeback-STOCKMAN201987-1"></a>[\[9\]](#ref-STOCKMAN201987).

$$\begin{equation}
\label{eq:HPE}
  \begin{bmatrix}
    X  \\
    Y  \\
    Z  \\
  \end{bmatrix}_F =
  \begin{bmatrix}
    1.94735469 & -1.41445123 & 0.36476327 \\
    0.68990272 & \phantom{-}0.34832189  & 0 \\
    0       & \phantom{-}0        & 1.93485343 \\
  \end{bmatrix}
  \begin{bmatrix}
    L  \\
    M  \\
    S  \\
  \end{bmatrix}
\end{equation}$$

In the reflective case, the spectral reflectance $S(\lambda)$ of a surface gets multiplied by the spectral power distribution of the reference illuminant $I(\lambda)$ used to illuminate the sample during measurement. The CIE XYZ values are scaled to the illuminant that results in the Y being one, as it represents relative luminance <a id="citeback-Schanda2007-3"></a>[\[5, p. 32\]](#ref-Schanda2007).

$$\begin{equation}
\begin{aligned}
X = \frac{1}{N} \sum_i \bar x_i S_i I_i \Delta \lambda \qquad\quad Y &= \frac{1}{N} \sum_i \bar y_i S_i I_i \Delta \lambda \qquad\quad Z = \frac{1}{N} \sum_i \bar z_i S_i I_i \Delta \lambda\\
\text{where } N &= \sum_i \bar y_i I_i \Delta \lambda
\end{aligned}
\end{equation}$$

The CIE XYZ model is useful, as it can be converted into the CIE 1931 xyY model, where the xy-plane represents the chromaticity, commonly visualized as the CIE 1931 xy-chromaticity diagram to show differences in gamut between color spaces or devices.

$$\begin{equation}
x = \frac{X}{X+Y+Z} \qquad\quad y = \frac{Y}{X+Y+Z}
\end{equation}$$


<figure id="fig:theory_overview" class="figure-container">
  <div class="subfigures-row">
    <!-- Subfigure (a) -->
    <figure id="fig:theory_1" class="sub-figure sub-figure-narrow">
      <img src="../assets/pandoc_tex_to_md/1_812.png" alt="Stimulus of illuminated object that meets the eye">
      <figcaption>(a) Stimulus of illuminated object that meets the eye</figcaption>
    </figure>
    <figure id="fig:theory_2" class="sub-figure sub-figure-narrow">
      <img src="../assets/pandoc_tex_to_md/2_812.png" alt="LMS as area under the response curves">
      <figcaption>
        (b) LMS as area under the response curves (<span class="arithmatex">\(\ref{eq:lms}\)</span>)
      </figcaption>
    </figure>
    <figure id="fig:theory_3" class="sub-figure sub-figure-wide">
      <img src="../assets/pandoc_tex_to_md/3.png" alt="Color converted to equivalent xy-chromaticity coordinates">
      <figcaption>
        (c) Color converted to equivalent xy-chromaticity coordinates using 
        <a href="#ref-CVRL_cie2012xyzcc2">[1]</a>, <a href="#ref-CVRL_ciexyzpr">[2]</a>
      </figcaption>
    </figure>
  </div>

  <!-- Shared Main Caption -->
  <figcaption aria-hidden="true">Fig. 2.2: From reflectance measurement to color specification</figcaption>
</figure>

##### <a id="sec:conversion-between-srgb-and-cie-xyz"></a>Conversion between sRGB and CIE XYZ

For digital images, the most common color space is sRGB with reference illuminant D65 <a id="citeback-Billmeyer2019-4"></a>[\[4, p. 203\]](#ref-Billmeyer2019). Its gamut is limited by the choice of its three monochromatic primaries as seen in Fig. <a href="#fig:theory_3" data-reference-type="ref" data-reference="fig:theory_3">2.2 (c)</a>. To interface between digital images in sRGB encoding and spectral measurements, the bidirectional conversion is required. To convert sRGB to CIE XYZ, we first have to scale the sRGB values to range $[0,1]$, then linearize the vector’s values by inverse sRGB companding with ($\ref{eq:sRGB_to_XYZ_1}$) <a id="citeback-Lindbloom2017_2-1"></a>[\[10\]](#ref-Lindbloom2017_2). Here C is R, G, or B.

$$\begin{equation}
\label{eq:sRGB_to_XYZ_1}
{C}_{\text{linear}} = \begin{cases}
        \frac{{C}_{\text{sRGB}} }{12.92}                            & \text{if } {C}_{\text{sRGB}} \leq 0.04045 \\
        \left(\frac{{C}_{\text{sRGB}} +0.055}{1.055}\right)^{2.4}   & \text{otherwise}
    \end{cases}
\end{equation}$$

The conversion matrix can be calculated with the gamut coordinates in the xy-plane for sRGB and the color space’s reference white point <a id="citeback-Lindbloom2017-1"></a>[\[11\]](#ref-Lindbloom2017).

$$\begin{equation*}
\label{eq:sRGB_to_XYZ_2}
\begin{Bmatrix}
x_r & y_r & x_g & y_g & x_b & y_b & X_{2^\circ} & Y_{2^\circ} & Z_{2^\circ}\\
0.64 & 0.33 & 0.3 & 0.6 & 0.15 & 0.06 & 0.95047 & 1.0 & 1.08883\\
\end{Bmatrix}
\end{equation*}$$

$$\begin{equation}
\label{eq:sRGB_to_XYZ_3}
\begin{aligned}
\begin{bmatrix}
    X_{\text{D65}}\\
    Y_{\text{D65}}\\
    Z_{\text{D65}}
\end{bmatrix} &= 
\begin{bmatrix}
        {S_r \frac{x_r}{x_r}}                   & {S_g \frac{x_g}{y_g}}                 & {S_b \frac{x_b}{y_b}} \\ 
        {S_r}                                   & {S_g}                                 & {S_b} \\ 
        {S_r \frac{1 - x_r - y_r}{y_r}}         & {S_g \frac{1 - x_g - y_g}{y_g}}       & {S_b \frac{1 - x_b - y_b}{y_b}}       
\end{bmatrix}
\begin{bmatrix}
R_{\text{linear}}\\
G_{\text{linear}}\\
B_{\text{linear}}
\end{bmatrix}\\
\text{ with } 
\begin{bmatrix}
        S_r\\
        S_g\\
        S_b
\end{bmatrix} &= 
\begin{bmatrix}
    \frac{x_r}{x_r} & \frac{x_g}{y_g} & \frac{x_b}{y_b} \\ 
    1 & 1 & 1 \\ 
    \frac{1 - x_r - y_r}{y_r} & \frac{1 - x_g - y_g}{y_g} & \frac{1 - x_b - y_b}{y_b}
\end{bmatrix}^{-1} 
\begin{bmatrix}
    X_{2^\circ}\\
    Y_{2^\circ}\\
    Z_{2^\circ}
\end{bmatrix}\\
\text{ results in } 
\begin{bmatrix}
    X_{\text{D65}}\\
    Y_{\text{D65}}\\
    Z_{\text{D65}}
\end{bmatrix} &= 
\begin{bmatrix}
        {0.4124564}                   & {0.3575761}                 & {0.1804375} \\ 
        {0.2126729}                                   & {0.7151522}                                 & {0.0721750} \\ 
        {0.0193339}         & {0.1191920}       & {0.9503041}       
\end{bmatrix}
\begin{bmatrix}
R_{\text{linear}}\\
G_{\text{linear}}\\
B_{\text{linear}}
\end{bmatrix}\\
\end{aligned}
\end{equation}$$

In the other direction, we convert $\text{XYZ}_{D65}$ to linear RGB with the inverse linear transformation <a id="citeback-Lindbloom2017_XYZ_to_RGB-1"></a>[\[12\]](#ref-Lindbloom2017_XYZ_to_RGB).

$$\begin{equation}
\left[\begin{matrix}R_{\text{linear}}\\G_{\text{linear}}\\B_{\text{linear}}\end{matrix}\right] = 
{\left[\begin{matrix}
    3.2404542 & -1.5371385 & -0.4985314 \\ 
    -0.9692660 & 1.8760108 & 0.0415560 \\ 
    0.0556434 & -0.2040259 & 1.0572252
\end{matrix}\right]} 
\left[\begin{matrix}X_{\text{D65}}\\Y_{\text{D65}}\\Z_{\text{D65}}\end{matrix}\right]
\end{equation}$$

Then we need gamma correction, also called companding, of the linear RGB values to get our final sRGB values. Here C is R, G, or B <a id="citeback-Lindbloom2017_XYZ_to_RGB-2"></a>[\[12\]](#ref-Lindbloom2017_XYZ_to_RGB).

$$\begin{equation}
C_{\text{sRGB}} = \begin{cases}
    12.92 C_{\text{linear}} & \text{if } C \leq 0.0031308 \\
    1.055 C_{\text{linear}}^{1/2.4} - 0.055 & \text{otherwise}
    \end{cases}
\end{equation}$$

We can convert these gamma-compressed values back to 8-bit by multiplying with 255 and rounding to integer, giving us the familiar sRGB triplet.

#### <a id="sec:color-appearance-models-and-color-imaging"></a>2.1.2 Color Appearance Models and Color Imaging

Up until now, the specifications are based on experimental data where illumination and viewing conditions are identical between target and match. Color reproducing devices and practical applications often require illumination that differs from D65, for example printing, photography and painting are customarily using D50 <a id="citeback-Oleari2015-6"></a>[\[2, p. 365\]](#ref-Oleari2015). If we have the CIE XYZ values calculated in D65, which is the reference illuminant for sRGB, but require D50, then we need a chromatic adaptation transform (CAT), like the Bradford, or the von Kries transformation, to convert D50 representations to D65 in order to match the white points and be able to covert the CIE XYZ values <a id="citeback-Chromatic_Adaptation-1"></a>[\[13\]](#ref-Chromatic_Adaptation).

A CAT is an important component of what are called color appearance models (CAM). CAMs allow the conversion, depending on their specification (e.g. CIECAM97s, CIECAM02), between environmental conditions and color appearance for individual human observers by incorporating physiologically based cone fundamentals (CIEPO2006) and a more comprehensive model of the human vision system <a id="citeback-Billmeyer2019-5"></a>[\[4, pp. 78–83\]](#ref-Billmeyer2019).[^7]

To manage the appearance of colors between imaging devices, namely printers and various display technologies, the *International Color Consortium* (ICC) designated the *profile connection space* (PCS) as the standard intermediary color space. A color engine performs the transformations declared in a device’s color profile to render the colors according to the device’s specifications (gamut mapping), which for most consumer hardware means into sRGB profile. Other profiles, like AdobeRGB, are used to accommodate the larger gamut of professional displays and CMYK printers <a id="citeback-Billmeyer2019-6"></a>[\[4, pp. 189–220\]](#ref-Billmeyer2019).[^8]

#### <a id="sec:color_difference"></a>2.1.3 Color Difference and Metameric Indexing

The psychophysical experiments of the late 1920s leading to the CIE XYZ color system were investigating what colors can be seen by the human observer. The MacAdams experiment of the early 1940s set out to test the mean tolerance in the human observer’s ability to assess color similarity. Using reference light of a specific target color and a second light with variable filters, both shining on a neutral background, the human subjects were to match the lights. The filter settings were compared, the CIE XYZ values calculated and the mean scattering around the standard plotted as ellipses around the target into the xy-chromaticity diagram, as seen in Fig. <a href="#fig:difference" data-reference-type="ref" data-reference="fig:difference">2.3</a>. A lack of uniformity in the ellipses’ shapes revealed that the CIE XYZ color space is inadequate to represent perceived color difference based on adjacency of points.

In 1976, the CIE conceived the CIELAB color space for both the CIE 1931 2° and CIE 1964 10° observers to address the issue and create a more uniform space inspired by the Munsell atlas.[^9] The conversion from CIE XYZ and CIELAB is stated in ($\ref{eq:cielab}$) <a id="citeback-Schanda2007-5"></a>[\[5, pp. 79–87\]](#ref-Schanda2007), <a id="citeback-Lindbloom2007_XYZ_to_Lab-1"></a>[\[14\]](#ref-Lindbloom2007_XYZ_to_Lab).[^10]

$$\begin{equation}
\label{eq:cielab}
\begin{aligned}
L &= 116 f_y - 16, a = 500(f_x - f_y), b = 200(f_y - f_z) \\
x_n &= \frac{X}{X_n}, y_n = \frac{Y}{Y_n}, z_n = \frac{Z}{Z_n} \\
f_x &= \begin{cases}
    \sqrt[3]{x_n}                       & \text{if }x_n > (24/116)^3 \\
    {\frac{841}{108} x_n + \frac{16}{116}}  & \text{else}
    \end{cases} \\
f_y &= \begin{cases}
    \sqrt[3]{y_n} & \text{if }y_n > (24/116)^3\\
    {\frac{841}{108} y_n + \frac{16}{116}} & \text{else}
    \end{cases} \\
f_z &= \begin{cases}
    \sqrt[3]{z_n} & \text{if }z_n > (24/116)^3 \\
    {\frac{841}{108} z_n + \frac{16}{116}} & \text{else}
    \end{cases} \\
\end{aligned}
\end{equation}$$

For example $\text{XYZ}_{n, D65} = (95.047, 100.000, 108.883)$ or $\text{XYZ}_{n, D50} = (96.422, 100.000, 82.521)$ could be used in ($\ref{eq:cielab}$) as reference illuminant <a id="citeback-Chromatic_Adaptation-2"></a>[\[13\]](#ref-Chromatic_Adaptation). The Euclidean distance between two colors in CIELAB space defines their CIELAB color difference metric ($\ref{eq:cielab_deltaEab}$) <a id="citeback-Schanda2007-6"></a>[\[5, pp. 79–87\]](#ref-Schanda2007).[^11]

$$\begin{equation}
\label{eq:cielab_deltaEab}
\Delta E_{ab}^{*} = [(\Delta L^*)^2 + (\Delta a^*)^2 + (\Delta b^*)^2]^{\frac{1}{2}}
\end{equation}$$

<figure id="fig:difference">
<img src="../assets/pandoc_tex_to_md/4_2.png" alt="Fig. 2.3: Reported ellipsoids of noticeable difference enlarged by a factor of ten (Ellipsoid data from [17, p. 309]; chromaticity calculated using [18], [19])" />
<figcaption aria-hidden="true">Fig. 2.3: Reported ellipsoids of noticeable difference enlarged by a factor of ten (Ellipsoid data from <span class="citation" data-cites="wyszecki_stiles_1982"><a id="citeback-wyszecki_stiles_1982-1"></a><a href="#ref-wyszecki_stiles_1982" role="doc-biblioref">[17, p. 309]</a></span>; chromaticity calculated using <span class="citation" data-cites="CVRL_cie2012xyzcc2 CVRL_ciexyzpr"><a id="citeback-CVRL_cie2012xyzcc2-1"></a><a href="#ref-CVRL_cie2012xyzcc2" role="doc-biblioref">[18]</a>, <a id="citeback-CVRL_ciexyzpr-1"></a><a href="#ref-CVRL_ciexyzpr" role="doc-biblioref">[19]</a></span>)</figcaption>
</figure>

Additional experimental data on perceived color difference was used to refine the color difference formula over the following decades to increase uniformity, the most recent version being the CIEDE2000 ($\Delta E_{00}$) formula <a id="citeback-Lindbloom2017_de00-1"></a>[\[20\]](#ref-Lindbloom2017_de00), <a id="citeback-10.1002_col.20070-1"></a>[\[21\]](#ref-10.1002_col.20070).[^12] A $\Delta E_{00}$ color difference of less than one is generally considered imperceptible to the average human observer <a id="citeback-techkonusa-1"></a>[\[22\]](#ref-techkonusa). In practice, color difference in the field of painting is usually based on the CIE 2° observer and D50 illuminant <a id="citeback-Oleari2015-7"></a>[\[2, p. 365\]](#ref-Oleari2015).

As mentioned in Section <a href="#sec:human_vision" data-reference-type="ref" data-reference="sec:human_vision">2.1.1</a>, metamerism is the fundamental mechanism of primaries based color reproduction. The quality of a metameric match is determined by its ability to retain similarity across relevant viewing conditions $n$, stated as the mixture’s metameric index (MI). It can be defined as the spectral difference to a standard, weighted by the perceptual impact of the difference for an observer $w_\lambda$.

$$\begin{equation}
  MI_{w, \text{RMS}} = \sqrt{\left(\sum_{\lambda = 1}^{n}(w_\lambda \Delta R_\lambda)^2 \right)/ n}
\end{equation}$$

If we have a target color with unknown spectrum, the MI may be defined as the average color difference for multiple relevant environments, weighted by the expected prevalence of the viewing condition $w_n$, or alternatively as the maximum color difference among all relevant conditions <a id="citeback-Billmeyer2019-10"></a>[\[4, pp. 157–168\]](#ref-Billmeyer2019).

$$\begin{equation}
  MI_{w, \text{CIEDE00}} = \frac{\sum_n w_n \Delta E_{00, n}}{\sum_n w_n}
\end{equation}$$

$$\begin{equation}
  MI_{\text{max}, \text{CIEDE00}} = \max(\Delta E_{00, n})
\end{equation}$$

The above formulas presuppose that at least one metameric match exists. If that is not the case and a small color difference between target color and mixture persists for the most relevant environment, we call it a parameric match. The MI of a parameric match is calculated differently, as per recommendation of the CIE. In ($\ref{eq:paramericCIE}$), the tristimulus values of the mixture under secondary lighting condition (D50) are scaled by the differences under primary conditions (D65) <a id="citeback-Billmeyer2019-11"></a>[\[4, p. 161\]](#ref-Billmeyer2019) with C corresponding to X, Y, or Z respectively.

$$\begin{equation}
\label{eq:paramericCIE}
C_{\text{corr, mix, D50}} = C_{\text{mix, D50}} \frac{C_{\text{target, D65}}}{C_{\text{mix, D65}}}
\end{equation}$$

Another metric is the color-inconstancy index (CII), stating how susceptible an object’s color appearance is to changes in lighting conditions. The formula is defined in ($\ref{eq:CII}$), where $\Delta H_{00}$ is the hue difference, as it is deemed the visually most problematic to change, between the object under two different illuminations, calculated by applying a CAT to the reference <a id="citeback-Billmeyer2019-12"></a>[\[4, pp. 164–165\]](#ref-Billmeyer2019).[^13]

$$\begin{equation}
\label{eq:CII}
  \text{CII} = |\Delta H_{00}|
\end{equation}$$

We can also consider process variability (PV), as the color difference we can expect to introduce when mixing the recipe on a specified scale by considering measurement uncertainties using the Monte Carlo method, further explained in Section <a href="#sec:theory_error_analysis" data-reference-type="ref" data-reference="sec:theory_error_analysis">2.4</a> <a id="citeback-Billmeyer2019-14"></a>[\[4, p. 187\]](#ref-Billmeyer2019).

### <a id="sec:optical-modeling-of-artists-paints"></a>2.2 Optical Modeling of Artist’s Paints

#### <a id="sec:color-as-a-materials-property"></a>2.2.1 Color as a Material’s Property

When an illuminant irradiates a material, the light can experience transmission, absorption and scattering, depending on the reflection and refraction that occurs. If a beam of light meets the smooth surface of a material with different refractive index (RI), the speed of light changes and specular reflection is observed, the intensity of which is described by Fresnel’s law in ($\ref{eq:fresnel}$) and the geometry of which is stated as Snell’s law in ($\ref{eq:snell}$). On a rough surface, the incident angle of the light is not uniform and therefore scattered according to its bidirectional reflectance distribution function (BRDF). This diffuse reflection also happens inside the material when the refracted rays meet various particles of different RI.

<figure id="fig:physics">
<img src="../assets/pandoc_tex_to_md/physics.png" alt="Fig. 2.4: Reflection and refraction within the paint layers" />
<figcaption aria-hidden="true">Fig. 2.4: Reflection and refraction within the paint layers</figcaption>
</figure>

While a material classified as transparent allows partial transmission of the incident light, an opaque object does not. In either case, the object’s color results from its absorption and scattering properties influencing the shape of the object’s reflectance curve. For turbid paints, the degree of transmission and scattering is dictated by the difference in RI between pigment particles and medium, where large differences result in increased scattering, and therefore opacity.

$$\begin{equation}
\label{eq:snell}
n_{1}\sin(\theta_{1}) = n_{2}\sin(\theta_{2})
\end{equation}$$

$$\begin{equation}
\label{eq:fresnel}
\begin{aligned}
R_{\text{parallel}} &= \left\{\frac{\cos(\theta_1) - [(n_{2}/n_{1})^2 - \sin(\theta_1)^2]^{0.5}}{\cos(\theta_1) - [(n_{2}/n_{1})^2 + \sin(\theta_1)^2]^{0.5}}\right\}^2 \\
R_{\text{perpendicular}} &= \left\{\frac{(n_{2}/n_{1})^2 \cos(\theta_1) - [(n_{2}/n_{1})^2 - \sin(\theta_1)^2]^{0.5}}{(n_{2}/n_{1})^2 \cos(\theta_1) - [(n_{2}/n_{1})^2 + \sin(\theta_1)^2]^{0.5}}\right\}^2 \\
R_{\text{unpolarized}} &= \frac{(R_{\text{parallel}} + R_{\text{perpendicular}})}{2}
\end{aligned}
\end{equation}$$

For unpolarized light with $\theta_1 = 0^\circ$, we reduce ($\ref{eq:fresnel}$) to the first Saunderson coefficient ($\ref{eq:saunderson}$). Of all the light entering the material, the fraction $(1 - K_2)$, where $K_2$ is the second Saunderson coefficient, is the fraction of light exiting the surface again from within <a id="citeback-Billmeyer2019-15"></a>[\[4, pp. 5–12\]](#ref-Billmeyer2019).

$$\begin{equation}
\label{eq:saunderson}
K_1 = \frac{n_2 - n_1}{n_2 + n_1}
\end{equation}$$

#### <a id="sec:skm"></a>2.2.2 Modeling Paints with the SaundersonKubelkaMunk Model

<figure id="fig:fluxes">
<img src="../assets/pandoc_tex_to_md/physics_copy.png" alt="Fig. 2.5: Simplified two-constant Kubelka–Munk model" />
<figcaption aria-hidden="true">Fig. 2.5: Simplified two-constant Kubelka–Munk model</figcaption>
</figure>

Beer expanded the Bouguer-Lambert law, which states that the internal transmittance $T_{\lambda, i}$ of a transparent material results from the material’s transmittance coefficient and scales exponentially with its thickness, by discovering that colorant concentration within the material also has exponential influence on the transmittance. These internal properties do not take into account Fresnel’s law at the surface, the measured transmittance $T_{\lambda, m}$ differs. To simplify these relationships, the absorbance $A_\lambda$ is defined as $A_\lambda = -\log_{10}(T_{\lambda, i}) = k_\lambda bc$, where $k_\lambda$ is the absorption coefficient, $b$ the thickness, and $c$ the colorant concentration <a id="citeback-Billmeyer2019-16"></a>[\[4, pp. 171–172\]](#ref-Billmeyer2019). While paint is based on a translucent medium, usually linseed oil or safflower oil, it is rendered optically thick by inhomogeneously suspended, non-luminous light scattering pigment particles of a size about one order of magnitude larger than the visible wavelengths; consequently introducing internal scattering events not considered in the Lambert-Beer law. Because of the particles’ size in reference to the visible light’s wavelengths, directional Mie-scattering is observed <a id="citeback-Oleari2015-8"></a>[\[2\]](#ref-Oleari2015). The incident light diffuses into many fluxes, resulting in an impractically complex problem that demands simplification. Kubelka–Munk introduced a two-constant model that assumes the light only travels perpendicular to the material’s surface, either from or towards it based on absorption $K_\lambda$ and scattering $S_\lambda$ properties of the material, as shown in Fig. <a href="#fig:fluxes" data-reference-type="ref" data-reference="fig:fluxes">2.5</a>. In either direction, the change in the amount of light across a section of the material results from reduction by absorption and scattering in the primary direction and additional light from the other direction’s scattering. In ($\ref{eq:fluxes}$), the wavelength dependant internal downwards flux $\Phi_{\downarrow, \lambda} \mathrel{\widehat{=}} i$ and the upward flux $\Phi_{\uparrow, \lambda} \mathrel{\widehat{=}} j$ are stated.

$$\begin{equation}
\label{eq:fluxes}
  \begin{aligned}
    \frac{di}{-dx} &= -(K_i(\lambda) + S_i(\lambda)) + S_j(\lambda) \\
    \frac{dj}{dx} &= -(K_j(\lambda)+ S_j(\lambda)) + S_i(\lambda) \\
  \end{aligned}
\end{equation}$$

The solution of these differential equations gives the internal reflectance of the material ($\ref{eq:r_lambda_i}$), where $a_\lambda = \left(\frac{K}{S}\right)_\lambda + 1$, $b_\lambda = \sqrt{a_\lambda^2 - 1}$, the paint support’s reflectance is $R_{\lambda, g}$ and its thickness is $X$.[^14] We are interested in the specific case of an opaque paint layer, the theoretical value for an infinitely thick layer. Here, the reflectance is independent of the paint support’s reflectance and reduces to ($\ref{eq:r_lambda_i_inf}$) <a id="citeback-Billmeyer2019-17"></a>[\[4, pp. 175–176\]](#ref-Billmeyer2019).

$$\begin{equation}
\label{eq:r_lambda_i}
R_i(\lambda) = \frac{\Phi_{\uparrow, \lambda}(x=0)}{\Phi_{\downarrow, \lambda}(x=0)} = \frac{1-R_{\lambda, g} [a_\lambda - b_\lambda \coth(b_\lambda S_\lambda X)]}{a_\lambda - R_{\lambda, g} + b_\lambda \coth(b_\lambda S_\lambda X)}
\end{equation}$$

$$\begin{equation}
\label{eq:r_lambda_i_inf}
R_{i,\infty}(\lambda) = 1 + \frac{K(\lambda)}{S(\lambda)} - \left[ \left(\frac{K(\lambda)}{S(\lambda)}\right)^2 + 2\frac{K(\lambda)}{S(\lambda)}\right]^\frac{1}{2}
\end{equation}$$

The absorption and scattering properties of a mixture of $v$ paints is given by ($\ref{eq:unit_KS_mix}$), also attained by transforming ($\ref{eq:r_lambda_i_inf}$) to ($\ref{eq:unit_KS}$).

$$\begin{equation}
\label{eq:unit_KS_mix}
\frac{K_{mix}(\lambda)}{S_{mix}(\lambda)} = \frac{\sum_v c_v K_v(\lambda)}{\sum_v c_v S_v(\lambda)}
\end{equation}$$

$$\begin{equation}
\label{eq:unit_KS}
\frac{K(\lambda)}{S(\lambda)} = \frac{(1-R_{i,\infty}(\lambda))^2}{2 R_{i,\infty}(\lambda)}
\end{equation}$$

As is the case for transparent materials, the internal values are calculated from reflectance measurements $R_{m}(\lambda)$ by applying Fresnel’s law. With $\theta = 0^\circ$, we use Saunderson correction at the air-paint border with $K_1 \approx \frac{(n(\lambda)-1)^2}{(n(\lambda)+1)^2}$ and $K_2 \approx 0.68\cdot n -0.56$, where $n$ refers to the refractive index, in this case of the linseed oil with $n \approx 1.48$ and $K_{\text{inst}} = 1 \text{ for } (di/0)$ or SPIN, otherwise $K_{\text{inst}} = 0 \text{ for } (de/0)$ or SPEX <a id="citeback-Oleari2015-9"></a>[\[2\]](#ref-Oleari2015).

$$\begin{equation}
R_{m}(\lambda) = K_{\text{inst}} K_1 + \frac{(1 - K_1)(1 - K_2)R_{i,\infty}(\lambda)}{1- K_2 R_{i,\infty}(\lambda)}.
\end{equation}$$

##### <a id="sec:colorant-characterization"></a>Colorant Characterization

Starting from reflectance measurements $R_m(\lambda)$, we are able to calculate possible mixtures of pigments with hitherto unknown concentrations $c_v$, that can match a target spectral reflectance by characterizing each pigment’s $K_v(\lambda)$ and $S_v(\lambda)$ coefficients, leaving the mixing law equations to be solved for $c_v$ only.

Characterization is initialized by finding the four unknown coefficients of two pigments, usually black and white, by assigning $S_W = 1$, and finding the rest via spectral reflectance measurements of three compositions; masstone white (W), masstone black (B), and a mixture (BW) where $c_B=3\%$ and $c_W=97\%$.[^15]

$$\begin{equation}
\begin{aligned}
K_W =& \frac{M_W}{S_W} \qquad\qquad\quad S_W = 1\\
S_B =& \frac{K_B}{M_B} \qquad\qquad\quad\ K_B = - \frac{c_W(M_W - M_{BW})}{(1-c_W)(M_B-M_{BW})}M_B\\
\end{aligned}
\end{equation}$$

For each additional pigment (C), two more measurements are required; either a mixture (CW) where $c_{C}=5\%$ and $c_W=95\%$ for organic pigments, or a mixture (CW) where $c_{C}=25\%$ and $c_W=75\%$ for inorganic pigments, and a second mixture (CB) where $c_{C}=99\%$ and $c_B=1\%$.

$$\begin{equation}
\begin{aligned}
S_C =& \left\{ \frac{(1-c_{CB})[M_{CB}S_B-K_B]}{c_{CB}} - \frac{(1-c_{CW})[M_{CW}S_W-K_W]}{c_{CW}} \right\} \frac{1}{M_{CW}-M_{CB}}     \\
K_C =& \left\{ \frac{(1-c_{CB})[M_{CB}S_B-K_B]}{c_{CB}M_{CB}} - \frac{(1-c_{CW})[M_{CW}S_W-K_W]}{c_{CW}M_{CW}} \right\} \frac{1}{1/M_{CW}- 1/M_{CB}}    
\end{aligned}
\end{equation}$$

$$\begin{equation}
M_{X} = \frac{(1-R_{i,\infty, X}(\lambda))^2}{2 R_{i,\infty, X}(\lambda)}\text{ where } X\in \{B, W, BW, CB, CW\}
\end{equation}$$

By using the obtained absorption and scattering coefficients, we can find the best metamerically matching combinations of pigments, the quality of which can be further evaluated and optimized with colorimetric methods like color difference specifications <a id="citeback-Oleari2015-10"></a>[\[2\]](#ref-Oleari2015).

### <a id="sec:theory_optimization"></a>2.3 Formulation Software and Optimization Methods

After approximating the absorption, scattering and Saunderson coefficients as described in Section <a href="#sec:skm" data-reference-type="ref" data-reference="sec:skm">2.2.2</a>, the mean reflectance factor root-mean-square error (RMS) is minimized between the measurements $\hat{y}$ and calculated spectra $y$ across the paint ladder as objective function, which is preferred over optimizing the coefficients directly <a id="citeback-Billmeyer2019-18"></a>[\[4, p. 178\]](#ref-Billmeyer2019).

$$\begin{equation}
  \overline{\mathrm{RMS}}=\frac{1}{k}\sum_{j=1}^{k}\mathrm{RMS}_j = \frac{1}{k}\sum_{j=1}^{k}\sqrt{\frac{1}{N}\sum_{i=1}^{N}\big(\hat{y}_i-y_i\big)^2}
\end{equation}$$

Formulation software uses a database of colorants’ properties to predict a mixture that matches the spectral or colorimetric target coordinates. Given the nonlinear relation between combinations of colorant concentrations and the target, nonlinear optimization needs to be performed to minimize the difference and propose feasible candidates. The standard approach is to minimize the color difference to the colorimetric target for each possible combination of colorants in the dataset. The number $x_k$ of combinations for selecting up to $k$ out of $n$ colorants is given in ($\ref{eq:binomial_coeff}$) <a id="citeback-Billmeyer2019-19"></a>[\[4, pp. 184–188\]](#ref-Billmeyer2019).

$$\begin{equation}
\label{eq:binomial_coeff}
  x_k = \sum_{i = 1}^{k} \binom{n}{k} = \sum_{i = 1}^{k} \frac{n!}{k!(n-k)!}
\end{equation}$$

#### <a id="sec:optimization-strategies"></a>Optimization Strategies

In that standard approach, the color matching problem is decomposed from a multimodal mixed-integer nonlinear problem, where all solutions of both the colorant selection and their ratios are determined, into subproblems that can be solved using local deterministic optimization.

The constraints of the color matching problem, like the sum-to-1 and non-negativity requirements for the variables, can be reformulated to allow the application of unconstrained optimization methods, for example by adding the softmax function over the optimization problem <a id="citeback-jax2018github-1"></a>[\[24, V. 0.11.2\]](#ref-jax2018github). In that unconstrained case, iterative line search strategies of the form ($\ref{eq:linesearch_general}$) are a dominant paradigm <a id="citeback-Nocedal2006-1"></a>[\[25, pp. 6, 18–20, 30\]](#ref-Nocedal2006). In this context, $c_k$ is the $k$-th coordinate in the iterative process and $\alpha_k p_k$ the step direction and length.

$$\begin{equation}
\label{eq:linesearch_general}
  c_{k+1} = c_k + \alpha_k p_k
\end{equation}$$

These methods calculate the search direction $p_k$ to reach the minimum in different ways. In the case of gradient descent (GD), the gradient of the objective function is used to find the direction of steepest decent and inform the next step. In this case, $p_k = - \nabla f_k$. The step size can be adaptive; Polyak step size considers the difference between current and optimal loss value and divides it by the steepness, the squared norm of the current gradient <a id="citeback-Oikonomou2025-1"></a>[\[26\]](#ref-Oikonomou2025). Newton’s methods additionally utilizes the function’s curvature properties, provided via the Hessian matrix, to find a path that converges faster, particularly in challenging terrain. As the Hessian matrix scales quadratically with the input dimension, it is expensive to calculate and thus quasi-Newton methods exist, that only approximate the Hessian to reduce computational cost <a id="citeback-Nocedal2006-2"></a>[\[25, pp. 20–25, 41–48\]](#ref-Nocedal2006).

Second-order methods create a quadratic approximation $a_k (p)$ ($\ref{eq:bfgs_quadraticapprox}$) of the decision landscape at a given coordinate by matching it to the objective function and its derivatives, as to progress along the path towards the minimum iteratively.

$$\begin{equation}
\label{eq:bfgs_quadraticapprox}
  a_k (p) = f_k + \nabla f_k^T p + \frac{1}{2} p^T B_k p
\end{equation}$$

To find the minimum of this second-order Taylor series expansion, the direction becomes $p_k = - B_k^{-1} \nabla f_k$, after taking the gradient with respect to $p$, equating that to zero and solving for $p_k$, it is the direction for minimizing $a_k(p)$ at iteration $k$.

An established algorithm to update the search direction containing the inverse Hessian approximation $B_k^{-1}$ is BFGS, defining it as the analytic solution to the constrained optimization problem demanding minimum change in the updated matrix from the last iteration, while satisfying the secant equation and keeping the matrix symmetric and positive definite. The secant equation describes the requirement, that the gradient of the updated approximation still has to match the objective function at the last iteration’s coordinate. <a id="citeback-Nocedal2006-3"></a>[\[25, pp. 136–143\]](#ref-Nocedal2006).

The step size $\alpha_k$ in that direction is then determined by a line search in agreement with the strong Wolfe conditions <a id="citeback-Nocedal2006-4"></a>[\[25, pp. 33–36\]](#ref-Nocedal2006).

Variants of the BFGS algorithm include the limited memory version (L-BFGS), calculating the direction $p_k$ directly from information gained during the $m$ most recent iterations, instead of updating a full inverse Hessian matrix approximation for each step to get $B_k^{-1} \nabla f_k$, and its bounded extension (L-BFGS-B), additionally supporting bounded input parameters <a id="citeback-Nocedal2006-5"></a>[\[25, pp. 176–184\]](#ref-Nocedal2006).

All optimization methods introduced above require the gradient of the objective function; it can be computed in several ways. Just as one would find derivatives manually by hand, symbolic differentiation refers to algorithmic calculus manipulation via fixed derivative rules. Numerical differentiation approximates the analytical derivative at a given coordinate with finite differencing along each dimension. Automatic differentiation calculates the gradient by decomposing the objective function into a graph of elementary operations with known derivatives, and applying the chain rule to form its evaluation trace <a id="citeback-Sapunov2024-1"></a>[\[27, pp. 85–93, 108–110\]](#ref-Sapunov2024).

#### <a id="sec:metaheuristic-strategies"></a>Metaheuristic Strategies

The standard approach to the color matching problem can become impractical; the number of combinations to search grows with ($\ref{eq:binomial_coeff}$), so a stochastic search of the global decision landscape is another option.

The particle swarm optimization (PSO) algorithm belong to the branch of swarm intelligence (SI) metaheuristics, which try to mimic the interaction of groups of animals, instead of natural selection processes, and are thus suited for a different body of optimization problems <a id="citeback-Yu2010-1"></a>[\[28, pp. 327–328\]](#ref-Yu2010).

PSO is population-based, hence the first step is the provision of its particles $i = 1, ..., \text{NP}$ with a starting location $\vec{x}^i$ in a $D$ dimensional space, and an initial evaluation via the fitness function. Each particle keeps a record of its own best result $p^i$ and the best value in the neighborhood of particles that it is privy to $p^{l_i}$. The selected neighborhood structure can be used to control the speed of information exchange, and thereby convergence. The particles also each have a velocity property $\vec{v}^i$ that is adjusted per generation according to the acceleration coefficients $\eta_1$ and $\eta_2$, the maximum velocity of a particle $v_{\text{max}}$ and the inertia coefficient $\omega$, all of which are user-defined control parameters. Each generation $t$, until the stop condition is met, the new velocity values for the individual coordinates $j = 1, ..., \text{D}$ of $\vec{v}^i$ is calculated with ($\ref{eq:PSO_velo}$) and the location of each particle is updated with ($\ref{eq:PSO_loc}$) <a id="citeback-Yu2010-2"></a>[\[28, pp. 339–343\]](#ref-Yu2010).[^16]

$$\begin{equation}
\label{eq:PSO_velo}
v^i_j(t+1) = \omega(t) v^i_j(t) + \eta_1 \text{rand}_1(p^i_j - x^i_j(t)) + \eta_2 \text{rand}_2(p^{l_i}_j - x^i_j(t))
\end{equation}$$

$$\begin{equation}
\label{eq:PSO_loc}
x^i_j(t+1) = x^i_j(t) + v^i_j(t+1)
\end{equation}$$

##### <a id="sec:meta-optimization"></a>Meta-Optimization

Meta-optimization refers to the process of finetuning another optimization algorithm’s control parameters to improve its performance when solving the primary optimization task <a id="citeback-Pedersen2010TuningS-1"></a>[\[30\]](#ref-Pedersen2010TuningS).

The control parameters of the metaheuristic algorithms, being applied to the color mixing problem, ideally facilitate the discovery of as many valid colorant combinations as possible while keeping computational cost minimal. Since the meta-objective function contains the metaheuristic optimization process, the meta-evaluation is more costly in comparison. The control parameter optimization framework Optuna implements the MOTPE[^17] algorithm to solve multi-objective problems and cover the control parameter space in a sample-efficient manner <a id="citeback-optuna_2019-1"></a>[\[32\]](#ref-optuna_2019), <a id="citeback-Ozaki2020-2"></a>[\[31\]](#ref-Ozaki2020).

#### <a id="sec:color-quantization"></a>Color Quantization

When it comes to reference image processing, to determine a reduced color palette for a digital image, color quantization algorithms are used to find a set of values that best represent the original image. The median cut algorithm accomplishes this by recursively partitioning the three-dimensional color space containing all colors found in the original image into progressively smaller enclosing boxes by splitting the container with the currently longest axis along that dimension at the median color coordinate among its constituents until the target number of boxes is reached, to then calculate the average color per box from its contents and choose it as representative value <a id="citeback-Heckbert1982-1"></a>[\[33\]](#ref-Heckbert1982).

#### <a id="sec:computational-geometry"></a>Computational Geometry

The gamut volume of a set of paints is the volume occupied by its mixtures’ coordinates in three-dimensional color space, such as CIELAB. One way to delimit the volume of a set of points in $\mathbb{R}^3$, representing the color coordinate resulting from combinations of paints, is the construction of its convex hull. The convex hull for a given point cloud can be defined as the intersection of all convex sets containing the points, a convex set being the region were the linear path between any two points included, is also fully contained in the region <a id="citeback-Matousek2002-1"></a>[\[34, p. 5\]](#ref-Matousek2002).

For constructing the convex hull, SciPy implements the Quickhull algorithm via Qhull for its `ConvexHull` method <a id="citeback-Virtanen2020-1"></a>[\[35, p. v1.14.1\]](#ref-Virtanen2020).[^18]

We will also come back to Carathéodory’s theorem, which confirms that any point within a three-dimensional convex hull can be reached by a convex combination of no more than four points that belong to the hull. A convex combination is a linear combination with the additional constraints, that the weights are nonnegative and have a sum of one <a id="citeback-Matousek2002-2"></a>[\[34, p. 6\]](#ref-Matousek2002). However, as the mixtures of paints trace a nonlinear path between the masstones, the resultant gamut is not always convex, and thus requires the convex hull’s generalization, the $\alpha$-shape for the set of sampled coordinates <a id="citeback-Edelsbrunner2014-1"></a>[\[37\]](#ref-Edelsbrunner2014), allowing for a more accurate determination of concave spacial extents.

What an $\alpha$-shape is, becomes clear when we look at the algorithm used for its construction. The `alphashape` python package relies on SciPy’s Delaunay triangulation method called `Delaunay`, which itself implements `qdelaunay` from Qhull, to generate an initial set of tetrahedrons from the point cloud provided.[^19] The tetrahedrons formed by Delaunay triangulation have the property, that its circumspheres, the sphere where all four vertices of the tetrahedron are on its surface, do not contain other points, are a tessellation of the convex hull <a id="citeback-Edelsbrunner2014-2"></a>[\[37\]](#ref-Edelsbrunner2014), and have a minimized maximum circumsphere radius for the given configuration of points <a id="citeback-Matousek2002-3"></a>[\[34, p. 120\]](#ref-Matousek2002). Then, all tetrahedrons with a circumshpere radius $R \geq \frac{1}{\alpha}$ are removed. An increased $\alpha$ results in a tighter shape, whereas $\lim_{\alpha \rightarrow 0^+} \alpha$ simply retains the convex hull. The algorithm determines whether a facet is internal or external by counting how often it appears among the remaining tetrahedrons. The surface facets are then used to generate the $\alpha$-shape object <a id="citeback-Bellock2019-1"></a>[\[39\]](#ref-Bellock2019). The choice of an optimal $\alpha$ value depends on the constraints we place upon the shape and the distribution of points in space. While the optimizer in the `alphashape` package does check for point inclusion and validity of the polygon using binary search, it does not consider watertightness, allowing punctured meshes, a property we want to avoid for a valid gamut <a id="citeback-Bellock2019a-1"></a>[\[40\]](#ref-Bellock2019a).

### <a id="sec:theory_error_analysis"></a>2.4 Measurement and Uncertainty

A measurand is the specification of a quantity to be measured, and because such a specification in inherently incomplete, the “true” value is uncertain. If the realized measurement does not add uncertainty through imperfect adherence to the specification, it is still subject to concrete systematic and random error components that are indeterminable. We characterize these errors with the uncertainty of the measurement by quantifying it in relation to how a probability distribution’s values’ attribution to the measurand is appropriate considering all procured information about the measurement process, as standard deviations. The authoritative *Guide to the Expression of Uncertainty in Measurement* (GUM) defines Type A uncertainty evaluation as statistical analysis of repeated measurements, mainly accounting for precision/random effects, and Type B as evaluation by non-statistical approaches, mainly accounting for accuracy/systematic effects via calibration and device specification. The analytical GUM framework states the combined variance ($\ref{eq:propagation}$) for a measurand $y = f(x_1​, x_2​, \dots , x_n​)$ with input quantities $x_i​$ and covariance $u(x_i,x_j)$ as the summation of all uncertainty components identified during evaluation as variances or covariances. The standard deviation being the positive square root of the variance <a id="citeback-JCGMGUM-1"></a>[\[41\]](#ref-JCGMGUM).

$$\begin{equation}
\label{eq:propagation}
  u_c^2(y) = \sum_{i=1}^{n} \left( \frac{\partial f}{\partial x_i} \right)^2 u^2(x_i) + 2 \sum_{i=1}^{n-1} \sum_{j=i+1}^{n} \frac{\partial f}{\partial x_i} \frac{\partial f}{\partial x_j} u(x_i, x_j)
\end{equation}$$

For the mixing of paints, we use a cumulative weighing procedure with the constraint of matching the overall target weight of the mixture, making the individual measurements dependent. To avoid the calculation of the covariance matrix and the partial derivatives required by the law of propagation of uncertainty, GUM Supplement 1 offers a numerical alternative utilizing the Monte Carlo method (MCM) with scale repeatability derived input standard deviations.[^20] With MCM, the input probability distributions are randomly sampled and used to attain results from the deterministic model; repeated sampling establishes the discrete output distribution <a id="citeback-JCGM101-1"></a>[\[42\]](#ref-JCGM101). We can further use the reduced chi-square metric $\chi_\nu^2$ to evaluate the goodness of the fit between the measurements, as observed values $y_{O}$, and the values expected via the characterization $y_{E}$ by considering the degrees of freedom $\nu = N - P$, where N is the number of measurements and P the number of parameters to fit, and $\sigma_{O}$ the uncertainty associated with the measurement <a id="citeback-Bevington2002-1"></a>[\[43, pp. 194–195\]](#ref-Bevington2002).

$$\begin{equation}
  \chi_\nu^2 = \frac{1}{\nu} \sum_{i=1}^{N} \frac{(y_{O,i} - y_{E,i})^2}{\sigma_{O,i}^2}.
\end{equation}$$

#### <a id="sec:spectrophotometric-measurements"></a>Spectrophotometric Measurements

A spectrophotometer quantifies the optical modulation between an influx illuminant’s radiance and the efflux port’s observed diffuse and specular reflection from the specimen’s surface present at the sampling aperture by finding the spectral reflectance factor $R(\lambda)$[^21] defined as the observed flux’s ratio to a perfect reflecting diffuser with $R(\lambda) = 1$ and a surface with Lambertian reflectance.[^22] The geometry is stated as *(&lt;influx angle&gt;:&lt;efflux angle&gt;)*, but a diffuse angle can be achieved by using an integration sphere[^23] and be noted as either “de” or “di”, respectively excluding or including the specular component present in the sphere for the efflux port. By using a second opening, also known as gloss trap, the Lambertian surface is interrupted at the symmetrical angle of the efflux port and the spectral component at its symmetric angle is excluded from the measurement <a id="citeback-Oleari2015-11"></a>[\[2, pp. 368–378\]](#ref-Oleari2015).

<figure id="fig:spectrophotometer">
<img src="../assets/pandoc_tex_to_md/drawing.png" alt="Fig. 2.6: Spectrophotometer with integrating sphere in (d:8°) geometry and spectrometer in Czerny–Turner configuration" />
<figcaption aria-hidden="true">Fig. 2.6: Spectrophotometer with integrating sphere in (d:8°) geometry and spectrometer in Czerny–Turner configuration</figcaption>
</figure>

The flux exiting the integrating sphere is focused by a lens and enters the spectrometer. Inside, the light gets dispersed by a dispersing element like a prism, and redirected, by use of mirrors and lenses, onto a planar measurement area. The two exit geometries are called mono- and polychromator, where the former is constructed of a single exit slit that captures one wavelength band at a time, and the latter made up of an array of slits and photodetectors to capture all bands of the spectrum at once. The polychromator’s detectors generally have lower sensitivity which necessitates lower resolving power (wider slits) to retain sufficient flux per detector <a id="citeback-Oleari2015-12"></a>[\[2, pp. 388–391\]](#ref-Oleari2015).

Inaccuracy sources for spectrophotometers include wavelength error, meaning the unintended shift of a set of sampling points along the spectral range, and radiometric error, meaning an error of the spectral values that may be correlated or not. These errors are higher impact for measurements including narrowband peaks. The radiometric scale can be skewed by an improperly set white, or black point. These shifts can be remedied by re-calibrating the instrument to a standard reference materials (SRMs) provided by metrological laboratories, or working standards provided with commercial instruments by the manufacturer <a id="citeback-Billmeyer2019-20"></a>[\[4, p. 129\]](#ref-Billmeyer2019).

Further sources include detector nonlinearity, or unsuppressed higher-order diffraction phenomena where spectral values are influenced by values that are multiples of themselves <a id="citeback-Schanda2007-8"></a>[\[5, p. 153\]](#ref-Schanda2007). The measurements are taken at a specific sampling interval with a specific bandwidth, which introduces inaccuracy. It is found that the error caused by a high band-pass is more significant than the one caused by higher sampling intervals for measuring non-self-luminous objects, therefore bandwidth correction should be used at bandwidths of more than $5\,\mathrm{nm}$ <a id="citeback-Schanda2007-9"></a>[\[5, p. 143\]](#ref-Schanda2007). Under the condition that the band-pass has twice the width of the sampling interval, so matching the latter to the bandwidth, and is a symmetric triangular function, ASTM E308 corrections can be applied to obtain improved tristimulus values from the measured reflectance data through reduced band-pass error.[^24] These weighing factors use Stearns and Stearns’ method to find the spectral value as if measured with zero bandwidth <a id="citeback-Schanda2007-10"></a>[\[5, pp. 154–158\]](#ref-Schanda2007).

Uncertainty introduced through imprecision is evaluated with repeatability and reproducibility[^25] metrics, as per ASTM recommendation based on 30 measurements. A metric to approximate the volume of the confidence ellipsoid for a set of repeated measurements is the *mean color difference from the mean* (MCDM) method in combination with a color difference formula with the mean as target color <a id="citeback-Billmeyer2019-22"></a>[\[4, pp. 125–126\]](#ref-Billmeyer2019).

$$\begin{equation}
\label{eq:MCDM}
\text{MCDM}_{\Delta E^*_{\text{ab}}} = \frac{\sum_{i=1}^{n} \sqrt{\left(L^*_i - \bar{L}^*\right)^2 + \left(a^*_i - \bar{a}^*\right)^2 + \left(b^*_i - \bar{b}^*\right)^2}}{n}
\end{equation}$$

Insufficient sample-preparation has been identified as major contributor to overall uncertainty through poorly formalized measurement procedures and error propagation <a id="citeback-Billmeyer2019-23"></a>[\[4, p. 113\]](#ref-Billmeyer2019). In the case of paint ladder preparation, the weighing stage exposes the sample to the scale’s uncertainty.

## <a id="sec:implementation"></a>3 Implementation

In this chapter we describe the implementation as outlined in Fig. <a href="#fig:main" data-reference-type="ref" data-reference="fig:main">1.1</a> based on the preliminary theory introduced in Chapter <a href="#sec:theory" data-reference-type="ref" data-reference="sec:theory">2</a>, starting with the creation of paint patches. The spectral distribution of each patch is recorded with a spectrophotometer and used for the initial colorant characterization by applying the two-constant Saunderson–Kubelka–Munk model. We then further optimize these values using additional measurements and summarize them in a colorant dataset. In the color formulation step, an optimization is used to find a combination of colorants that matches a colorimetric target value. All found solutions are ordered based on additional metrics, such as metameric index, color inconstancy and susceptibility to process variability, meaning the impact of expected weighing error during color reproduction. Finally, we present a method of extracting suitable target values and an image outline for reproduction from a reference image through image processing.

### <a id="sec:physical-measurements"></a>3.1 Physical Measurements

In this section, we demonstrate how to create and take the physical measurements used as input for the color formulation system. We use a set of 8 acrylic paints, because acrylic paint as a medium has shorter drying time compared to the other common turbid paint medium of oil paint. The colorant count is limited to 8 due to paint availability, and not due to limitations by the characterization and formulation processes themselves.

#### <a id="sec:paint-ladder-preparation"></a>Paint Ladder Preparation

Colorant characterization necessitates spectrophotometric measurements to calculate the absorption and scattering coefficients of each paint. Prior to the measurement, the paint sample patches have to be prepared by precisely measuring and mixing paint combinations, as required by the Kubelka-Munk model, and then applying them uniformly onto a paint surface.

Since we are interested in the production of opaque layers of color, rather than controlling the thickness of the paint layer, we merely need to verify the film opacity through the (visually) perceptual disappearance of a high-contrast background pattern and a correct ratio of constituent paints in the mixture.

As paint surface, we chose a medium-density fiberboard covered in gesso for increased rigidity and decreased surface structure, as compared to canvas. The fiberboard is sectioned into a checked pattern. Each roughly square opening is then half covered by an opaque black acrylic paint layer to create a stark contrast with the white gesso. The paint is smoothly applied with a palette knife, avoiding the typical grooves created by brushes.

##### <a id="sec:weighing-technique"></a>Weighing Technique

A paint sample should be mixed as precisely as possible, since this input data influences the quality of the mixing system’s results. The paints are mixed by percentage of weight.

A high precision scale is used to weigh tint and colorant mass to create accurate paint mixtures. A measurement process in accordance with the measurement instrument requirements needs to be established and followed to minimize measurement bias and uncertainty that could propagate to later stages of the color formulation system. To avoid excessive weighing error, the scale precision needs to be verified to determine the minimum acceptable amount of paint to use for the sample patches.

Here, the G&G PLC100B-C milligram precision scale is used for weighing.[^26] The scale has been calibrated with the provided G&G 100g weight and operated in accordance with the provided manual and in a stable environment. According to the manufacturer, the instrument has a reproducibility of $\pm 5d$, where $d = 0.001\,\mathrm{g}$. To create an accurate paint mixture, only the ratio between two successive measurements is of interest, not the scale offset. To find a more suitable value for the short term repeatability, we performed an error analysis through repeated measurements and found the standard deviation among 30 successive measurements to be significantly smaller at less than $1\,\mathrm{mg}$. A detailed account of this process is given in Section <a href="#sec:error_analysis" data-reference-type="ref" data-reference="sec:error_analysis">4.1</a> on error analysis. Based on these findings, the weight of a mixture to cover a single sample patch is chosen to sum up to $400\,\mathrm{mg}$, to balance preparation cost and accuracy.

##### <a id="sec:sets-of-paint-sample-patches"></a>Sets of Paint Sample Patches

The set of paints used for the patches is *Winsor & Newton Professional Acrylic*.[^27] The mixtures are placed on the fiberboard in the specified pattern given in Tab. <a href="#tab:paintladder_acrylic" data-reference-type="ref" data-reference="tab:paintladder_acrylic">3.1</a>.[^28] As a visual reference, Fig. <a href="#fig:patches_acrylic_v1" data-reference-type="ref" data-reference="fig:patches_acrylic_v1">3.1</a> shows the resulting colors of these mixtures. Beyond the mixtures required for initial characterization, as stated in Section <a href="#sec:skm" data-reference-type="ref" data-reference="sec:skm">2.2.2</a>, we chose to add the masstone patch and four more mixtures with titanium white tint for each chromatic colorant, and additional mixtures between titanium white and ivory black, to extend the dataset within the spacial constraints of the fiberboard used. The impact of the dataset make-up, in terms of patch creation per colorant, is investigated in Section <a href="#sec:error_analysis" data-reference-type="ref" data-reference="sec:error_analysis">4.1</a>.

<figure id="fig:patches_acrylic_v1" data-latex-placement="H">
<img src="../assets/pandoc_tex_to_md/patches_acrylic_v2.jpg" alt="Fig. 3.1: Grid of paint patches used for colorant characterization of the acrylic paints" />
<figcaption aria-hidden="true">Fig. 3.1: Grid of paint patches used for colorant characterization of the acrylic paints</figcaption>
</figure>

<figure id="tab:paintladder_acrylic" data-latex-placement="H">
<img src="../assets/tables/tab_paintladder_acrylic.png" alt="Tab. 3.1: Grid of paint mixtures used for colorant characterization of acrylic paints (in percent of weight)" />
<figcaption aria-hidden="true">Tab. 3.1: Grid of paint mixtures used for colorant characterization of acrylic paints (in percent of weight)</figcaption>
</figure>


#### <a id="sec:spectrophotometer-measurements"></a>Spectrophotometer Measurements

Once the patches of paint are completely dry and remain opaque, the spectrophotometric measurements are taken.[^29] The spectrophotometer used is the *Variable Spectro 1 Pro* which uses (di:8°) geometry <a id="citeback-variableinc2025-1"></a>[\[46\]](#ref-variableinc2025). The device is calibrated according to the manufacturer’s instruction. The paint patches are cleaned from dust accumulated during the drying process before taking the measurements. The error analysis of the instrument is given in Section <a href="#sec:error_analysis" data-reference-type="ref" data-reference="sec:error_analysis">4.1</a>. The measurements are to be placed in regular lighting conditions several days before the measurements are taken in order to avoid dark yellowing, a temporary color change that can be observed in some paints if they are exposed to low light for extended periods of time <a id="citeback-Townsend2011-1"></a>[\[47\]](#ref-Townsend2011). With the sampling aperture of $8\,\mathrm{mm}$ diameter, the spectrophotometer is placed on a patch and the spectral reflectance factor is recorded in $10\,\mathrm{nm}$ steps between $400\,\mathrm{nm}$ and $700\,\mathrm{nm}$, resulting in an array of 31 data points unique to this paint patch.

The measured reflectance factor arrays are extracted from the spectrophotometer as comma separated values and imported into a spreadsheet following the color mixing system’s input data format, annotating the spectra with their respective paint concentrations as shown in Tab. <a href="#tab:spreadsheet_input_format" data-reference-type="ref" data-reference="tab:spreadsheet_input_format">B.9</a>. The colorimetric database, to be generated by the formulation system, uses this formatted spreadsheet as input.

### <a id="sec:colorant-characterization-1"></a>3.2 Colorant Characterization

With all measurements taken, and their colorant composition annotated, we calculate the K and S parameters of each respective paint, as well as consider the two Saunderson correction parameters $K_1$ and $K_2$, using the two flux Saunderson–Kubelka–Munk model presented in Section <a href="#sec:skm" data-reference-type="ref" data-reference="sec:skm">2.2.2</a>. They represent our first guess for the physical characteristic of the colorant. The colorant composition annotated measurements are filtered for a colorant’s tint ladder, meaning measurements of patches composed of either the pure tint or a mixture of tint and the colorant in question.

<figure id="fig:generate_KS_dict">
<img src="../assets/pandoc_tex_to_md/unmix_cc.png" alt="Fig. 3.2: Simplified flowchart of the colorant characterization function generate_KS_dict()" />
<figcaption aria-hidden="true">Fig. 3.2: Simplified flowchart of the colorant characterization function <code>generate_KS_dict()</code></figcaption>
</figure>

In the following optimization, through the iterative method L-BFGS-B presented in Section <a href="#sec:theory_optimization" data-reference-type="ref" data-reference="sec:theory_optimization">2.3</a>, we adjust solution array $x$ by minimizing loss as the objective function’s return value. This iterative method was selected among all available strategies offering constrained nonlinear optimization, constrained as the optical parameters can not be negative, in the `scipy.optimize.minimize()` function because of its speed, performance and after visual evaluation of the resulting spectral distributions.[^30] The bounds limit Saunderson coefficients $K_1$ and $K_2$ to a range around the expected values stated in Section <a href="#sec:skm" data-reference-type="ref" data-reference="sec:skm">2.2.2</a>, while the K and S values are bounded to positive values. The values of the optimized colorant dataset, and the magnitude of changes applied to the inital guess via the function `generate_KS_dict()` explicated in Fig. <a href="#fig:generate_KS_dict" data-reference-type="ref" data-reference="fig:generate_KS_dict">3.2</a>, are visualized in Fig. <a href="#fig:KS_dict_visualization" data-reference-type="ref" data-reference="fig:KS_dict_visualization">3.3</a>.[^31] Specifically, this shows the tint ladders with the white paint; using the keyword argument `includeCB=True`, we can expand the characterization input to a secondary tint. For that, we used a mixture of colorant with a black paint. The impact on characterization fit is investigated in Section <a href="#sec:error_analysis" data-reference-type="ref" data-reference="sec:error_analysis">4.1</a>.

The array $x$ contains 64 decimal numbers, and is the concatenation of $K_1$, $K_2$, as well as 31 values for each K and S. In each iteration of the optimization, a model function is used to calculate the spectral distribution that results from using the current guess for $x$ as the values to formulate the colors of the colorant’s paint ladder using the Saunderson–Kubelka–Munk method. The residuals between the calculated spectral distributions and the physical measurements are calculated for each combination at each wavelength and returned as a cumulative RMSE. By minimizing this RMSE as return value of the objective function, the values of $x$ approach the true characteristic of the paints’ optical properties. The reported error for the entire dataset in Tab. <a href="#tab:paintladder_acrylic" data-reference-type="ref" data-reference="tab:paintladder_acrylic">3.1</a> is $\text{RMSE} = 1.087 \times 10^{-2}$, if we base the characterization on the measurements shown in Fig. <a href="#fig:KS_dict_visualization" data-reference-type="ref" data-reference="fig:KS_dict_visualization">3.3</a>. Since it has to be performed only once per dataset, the calculation time is of lesser concern.[^32]

<figure id="fig:KS_dict_visualization" data-latex-placement="H">
  <div class="subfigure-grid-16">
    <!-- Row 1 -->
    <figure class="sub-item">
      <img src="../assets/ksdict/Cadmium_Red_Light.png" id="fig:KS_dict_1" alt="(a)">
      <figcaption>(a)</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/ksdict/Cadmium_Red_Light_KS.png" id="fig:KS_dict_2" alt="(b)">
      <figcaption>(b)</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/ksdict/Cadmium_Yellow_Med.png" id="fig:KS_dict_3" alt="(c)">
      <figcaption>(c)</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/ksdict/Cadmium_Yellow_Med_KS.png" id="fig:KS_dict_4" alt="(d)">
      <figcaption>(d)</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/ksdict/Dioxazine_Purple.png" id="fig:KS_dict_5" alt="(e)">
      <figcaption>(e)</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/ksdict/Dioxazine_Purple_KS.png" id="fig:KS_dict_6" alt="(f)">
      <figcaption>(f)</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/ksdict/Ivory_Black.png" id="fig:KS_dict_7" alt="(g)">
      <figcaption>(g)</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/ksdict/Ivory_Black_KS.png" id="fig:KS_dict_8" alt="(h)">
      <figcaption>(h)</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/ksdict/Phthalo_Blue_Green.png" id="fig:KS_dict_9" alt="(i)">
      <figcaption>(i)</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/ksdict/Phthalo_Blue_Green_KS.png" id="fig:KS_dict_10" alt="(j)">
      <figcaption>(j)</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/ksdict/Phthalo_Green_Blue.png" id="fig:KS_dict_11" alt="(k)">
      <figcaption>(k)</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/ksdict/Phthalo_Green_Blue_KS.png" id="fig:KS_dict_12" alt="(l)">
      <figcaption>(l)</figcaption>
    </figure>
  </div>
  <figcaption>
    Fig. 3.3: Acrylic paints optimization (continues in Fig. <a href="#fig:KS_dict_visualization_2" data-reference-type="ref" data-reference="fig:KS_dict_visualization_2">3.4</a>)
  </figcaption>
</figure>

<figure id="fig:KS_dict_visualization_2" data-latex-placement="H">
  <div class="subfigure-grid-16">
    <figure class="sub-item">
      <img src="../assets/ksdict/Titanium_White.png" id="fig:KS_dict_13" alt="(m)">
      <figcaption>(m)</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/ksdict/Titanium_White_oleari.png" id="fig:KS_dict_14" alt="(n)">
      <figcaption>(n)</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/ksdict/Ultramarine_Blue.png" id="fig:KS_dict_15" alt="(o)">
      <figcaption>(o)</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/ksdict/Ultramarine_Blue_KS.png" id="fig:KS_dict_16" alt="(p)">
      <figcaption>(p)</figcaption>
    </figure>
  </div>
  <figcaption>
    Fig. 3.4: Acrylic paints optimization (continuation of Fig. <a href="#fig:KS_dict_visualization" data-reference-type="ref" data-reference="fig:KS_dict_visualization">3.3</a>)
  </figcaption>
</figure>


#### <a id="sec:gamut"></a>Gamut

The gamut created from the acrylic dataset is approximated in Fig. <a href="#fig:gamut" data-reference-type="ref" data-reference="fig:gamut">3.5</a>.[^33] It overlaps with the sRGB color space, but fails to contain it; color formulation for uncontained coordinates is not possible and requires additional paint primaries. We create a point cloud that covers the boundary of the gamut by generating various mixtures. Because the relation between mixing ratios of primaries and the resulting color coordinate is nonlinear, so is the employed step size. Further, we use voxel based downsampling to unify the point density. The gamut shape in CIELAB color space necessitates finding the $\alpha$-shape for a more precise approximation, compared to a simple convex hull representation. The optimal $\alpha$ value, one that maintains the shape as a single, watertight object that contains all points of the dataset while being as tight as possible, is found for both the sRGB color cube and the paint set. In CIELAB, the sRGB object has a volume of $801809.335 {\Delta E^*_{\text{ab}}}^3$ and the paint set of $277457.099 {\Delta E^*_{\text{ab}}}^3$ for the D65 illuminant. We find that the intersection volume of the paint set is ($32.6069 \pm 0.1229$)% of the sRGB color space, determined by a Monte Carlo integration using the mean of the ratios across 6 trials with a cumulative 240000 points.[^34]

Considering the primary source for formulation targets, for example photographs of natural scenes in daylight, we can define an effective gamut, not in reference to a color space, but in reference to the colors predominant in a specific set of reference images. The Microsoft “Common Objects in Context” (MS COCO) dataset is compiled to improve general understanding of scenes for computer vision models, we assume its intrinsic diversity to mirror the expected color formulation use case <a id="citeback-Lin2014-1"></a>[\[49\]](#ref-Lin2014). We find a coverage of $\frac{59}{100}$ for the acrylic paint set and the MS COCO 2017 validation dataset <a id="citeback-coco2017val-1"></a>[\[50\]](#ref-coco2017val). This indicates that the colors present in the dataset are predominantly found in the paint set’s gamut.[^35] This informs us about composition of the evaluation target selection; it should reflect this portion of unmixable target values.

<figure id="fig:gamut" data-latex-placement="H">
    <figure class="sub-item">
      <img src="../assets/pandoc_tex_to_md/alphashape_1.png" style="width:100.0%" id="fig:alphashape_1" alt="(a)">
      <figcaption>(a)</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/pandoc_tex_to_md/alphashape_2.png" style="width:100.0%" id="fig:alphashape_2" alt="(b)">
      <figcaption>(b)</figcaption>
    </figure>
<figcaption>Fig. 3.5: Approximate gamut of the acrylic paint dataset in CIELAB and its coverage of the sRGB color cube</figcaption>
</figure>

### <a id="sec:implementation_formulation"></a>3.3 Recipe Formulation

With a colorimetric database of artist’s paints at hand we continue with the next step, creating mixtures of pigments and converting the resulting spectral power distribution to the target color space. In this implementation, as sRGB is the de facto color profile standard for consumer hardware and its hexadecimal notation, simply referred to as HEX, compact, the function accepts either HEX values and converts them internally to CIE XYZ, or CIE XYZ directly.

By calculating mixtures of paints via the Saunderson–Kubelka–Munk model, we can arbitrarily combine colorants from our database and get a corresponding spectral distribution. From here, the next step is to find a matching combination of colorants for a given target value in a specific color space. As shown in the flowchart in Fig. <a href="#fig:flowchart_unmix" data-reference-type="ref" data-reference="fig:flowchart_unmix">3.6</a>, three methods are implemented.

For all valid candidates returned by those optimization methods, a metameric index (MI), a color inconstancy index (CII) and a process variability metric are calculated and ranked according to user-defined weights. Among the candidates, the best colorant combination is chosen for the target value.

Part of the real world application of this color mixing process is the actual reproduction of the recipes using a scale. Thus, from the reference image in our image manipulation software, we extracted both a colormap and its color distribution by pixel count. The concentrations are converted to absolute weights required for this mixture, by using information about the digital reference image and the physical area to be painted. Once all targets have been processed, the function returns a formatted list of recipes.

<figure id="fig:flowchart_unmix" data-latex-placement="H">
<img src="../assets/pandoc_tex_to_md/unmix.png" style="width:90.0%" alt="Fig. 3.6: Simplified flowchart of the color formulation function calc_unmix_results()" />
<figcaption aria-hidden="true">Fig. 3.6: Simplified flowchart of the color formulation function <code>calc_unmix_results()</code></figcaption>
</figure>

#### <a id="sec:methods"></a>Methods

We present three approaches to the color matching problem, titled L-BFGS-B, PSO and JAX. Finding the minimal viable solution to the color mixing problem in terms of colorant count is helpful, since the colorant count in a formulation impacts the usefulness of the recipe, as prescribing more constituents than required introduces process error and cost. For color matching software, as noted in <a id="citeback-Billmeyer2019-24"></a>[\[4, p. 186\]](#ref-Billmeyer2019), the convention is that every combination of colorants is tested separately.

If we were to consider every combination of $n$ colorants to find the optimal subset, i.e. the best paint mixture according to a given metric, we face the computational cost of the power set with $\Theta(2^n)$.[^36] To avoid this complexity, we can limit the number of primaries that make up a mixture.

With colorant selection limited to a constant amount, for example $k=4$ ($\ref{eq:binom4}$), we can deduce from ($\ref{eq:binomial_coeff}$) that this combinational component alone adds a worst-case asymptotic growth of $\text{O}(n^k)$ to this approach’s computational cost.

$$\begin{equation}
\label{eq:binom4}
\binom{n}{4} = \frac{n!}{4!(n-4)!} = \frac{n(n-1)(n-2)...1}{4!(n-4)(n-5)...1} = \frac{n(n-1)(n-2)(n-3)}{4!} = \frac{n^4 - 6n^3 + 11n^2 - 6n}{24}
\end{equation}$$

As noted in <a id="citeback-Billmeyer2019-25"></a>[\[4, p. 186\]](#ref-Billmeyer2019), the human vision’s three degrees of freedom dictate the number of colorants required to form a matching sensation. To better understand the impact of $k$, as the maximum number of colorants to combine out of a set of $n$, in relation to $n$, we calculated the convex hull for all $\sum_{i = 1}^{k} \binom{n}{k}$ colorant combinations and compare the union of their volumes to the volume of the full set of n colors. The issue with this approach is Carathéodory’s theorem which limits the investigation to $k=4$, hence using convex hulls to approximate the subset volumes is too inaccurate. By using $\alpha$-shapes, we can avoid this issue and get a more accurate value on the percentage of the color space covered by subsets of different lengths $k$. With $\alpha$-shapes too, we found that $k=4$ results in $100\%$ coverage of the full paint set’s gamut. At least for the acrylic and oil characterizations presented, the worst-case cost of testing all combinations of up to four colorants is $\text{O}(n^4)$; there appear to be no mixtures of five or more paints, that match colors a set of four would not have been able to.[^37]

##### <a id="sec:l-bfgs-b-l-bfgs-bad-and-jax-implementation"></a>L-BFGS-B, L-BFGS-B+AD and JAX Implementation

It is reasonable to limit the search space to four colorants and perform an exhaustive search on each combination as a subproblem using local optimization approaches, thereby finding the minimal viable solutions to the color mixing problem. We create a list of all possible combinations of the available colorants up to any four colors. For each combination, the objective function is called to find the color difference between a colorimetric target in form of an CIELAB specification and the CIELAB value that results from combining the available colorants in concentrations that minimize the color difference. This optimization is performed by the L-BFGS-B algorithm explained in Section <a href="#sec:theory_optimization" data-reference-type="ref" data-reference="sec:theory_optimization">2.3</a>, where the possible values for each individual colorant are bounded to $[0, 1]$, and the sum of all colorants is required to equal one, as these values represent their weight ratios. The initial guess is determined through evaluation of five random concentration combinations, and selection of the initial ratio with the lowest color difference to the target. The process stops when the current iteration’s calculated color differences is smaller than the given tolerance value, or when it reaches the iteration maximum. Is no suitable combination found, the combination with the smallest color difference is returned. If one is found, this implementation continues the optimization for all other combinations that are smaller or equal in colorant count and adds them as candidates as well. See Fig. <a href="#fig:methods_flowchart" data-reference-type="ref" data-reference="fig:methods_flowchart">3.7</a> for a flowchart of this, and the calculation methods presented hereafter.

The SciPy implementation of the L-BFGS-B algorithm defaults to numerical differentiation via finite differences to estimate the Jacobian, used to determine the next step for loss minimization <a id="citeback-Virtanen2020-3"></a>[\[35, p. v1.14.1\]](#ref-Virtanen2020). This introduces approximation error and computational cost, as we need to evaluate each dimension of the decision space, by adjusting the respective parameter in isolation, for each step. Mapping colorant concentrations to a color difference with a target color, using the $\Delta E_{00}$ metric as loss value, makes manual differentiation complex and therefore prone to error. Instead, we can use automatic differentiation (AD) to find the gradient with respect to the input parameters and provide it as the Jacobian. To find the gradient, AD takes the objective function and breaks it down into a combination of elementary functions with known derivatives <a id="citeback-Sapunov2024-2"></a>[\[27, pp. 85–93\]](#ref-Sapunov2024).

To build the computation graph, also called the evaluation trace of the intermediary variables, the objective function needs to be refactored into a tracer-compatible markup <a id="citeback-Sapunov2024-3"></a>[\[27, pp. 108–110\]](#ref-Sapunov2024). Further, the objective function needs to define a deterministic mapping between input and output, as well as not change external states (no side effects), both of which is achievable for our color formulation problem <a id="citeback-Sapunov2024-4"></a>[\[27, pp. 74–75, 128\]](#ref-Sapunov2024).

To maintain consistency with our functional, NumPy-based codebase, we selected the JAX framework to integrate AD with the SciPy optimization method. In contrast to other AD implementing packages, like TensorFlow and PyTorch, not only does JAX better suit our functional programming architecture, it also makes the conversion of the objective function trivial due to the provided `jax.numpy` wrapper utility <a id="citeback-Sapunov2024-5"></a>[\[27, pp. 95–98\]](#ref-Sapunov2024).

With numerical differentiation, we used normalization of the intermediate optimizer values to attain a sum-to-1 constraint within the unconstrained L-BFGS-B optimizer, which ceases to work with the exact gradients returned by JAX. While we could switch to an optimizer with native constraint support, we can also use the softmax function to realize the sum-to-1 constraint within L-BFGS-B <a id="citeback-jax2018github-2"></a>[\[24, V. 0.11.2\]](#ref-jax2018github). Since both options work, we chose to stay with L-BFGS-B for comparability.[^38]

Beyond AD, JAX offers additional function transformations, which are composable by design and allow further optimization. For one, the combinational approach requires us to consider each colorant combination and optimize their concentrations to match the target. Instead of looping through all colorant combinations sequentially, we can instantiate them as a multidimensional array and use the `jax.vmap()` transformation to vectorize the optimization along that input axis. Not only does this automatic vectorization improve performance, but since the objective function remains unchanged, it does so without adding complexity to the codebase, as opposed to manual vectorization <a id="citeback-Sapunov2024-6"></a>[\[27, pp. 152–175\]](#ref-Sapunov2024).

Now, not only the objective function but also the optimization algorithm itself needs to be traced by JAX, to enable batch optimization. Instead of using a JAX-compatible equivalent to SciPy’s L-BFGS-B algorithm, we found that a two-stage optimization scheme, using a vectorized gradient descent (GD) algorithm to find viable colorant combinations at first, and then sequentially looping through those candidates with SciPy’s L-BFGS-B, initialized with the first-stage’s approximate solutions and gradients provided by JAX, results in better performance. Our simple GD algorithm uses the information from `jax.value_and_grad()` and a version of the Polyak step size, called $\text{SPS}_{\text{safe}}$, to find the next step with an adaptable learning rate <a id="citeback-Oikonomou2025-2"></a>[\[26\]](#ref-Oikonomou2025).

A third composable function transformation offered by JAX is just-in-time (JIT) compilation to hardware optimized XLA. During the first execution of a JIT-wrapped function, JAX tracks all operations performed on all JAX primitives. This tracing returns the Jax internal representation for any input of the given dimensions and data types, and would need to be retraced if those properties were to change. For this reason, we use a mask to define the number of active colorants, instead of changing the number of colorants passed to the GD optimizer. The internal representation is optimized, for example by combining primitives to minimize memory usage and better utilize the available hardware, to native machine code by the XLA compiler <a id="citeback-Sapunov2024-7"></a>[\[27, pp. 119–139\]](#ref-Sapunov2024). The JAX calculation method uses all three transformations to decrease wall time, while maintaining accuracy.

##### <a id="sec:pso-implementation"></a>PSO Implementation

The asymptotic cost of testing every combination becomes inviable for large amounts of colorants. Metaheuristic optimization can be used to find solutions in complex solution landscapes without getting stuck in local minima. For many algorithm designs, such as the one discussed below, the asymptotic cost is independent of dimensionality $n$, as the input colorant count, of the problem.

The algorithm choice depends on the structure of the problem to be solved. We can state the color matching problem in various ways, for example we could construct it as a multi-objective problem, by including an additional metric besides color difference, like PV, into the search landscape. Because metaheuristics are stochastic, we can not be certain about the quality of the solution returned, and therefore need a rigorous reference for performance assessment, which the gradient-based approaches offer.

For this approach, we chose to construct the problem close to those for comparability, and selected particle swarm optimization (PSO) as algorithm from those available in the `pygmo` package, because it is suited for the single-objective, unconstrained problem at hand <a id="citeback-Biscani2020-1"></a>[\[52\]](#ref-Biscani2020).[^39] As presented in Fig. <a href="#fig:methods_flowchart" data-reference-type="ref" data-reference="fig:methods_flowchart">3.7</a>, we used a lexicographical optimization approach by first finding valid solutions of up to four colorants resulting in a low color difference, by utilizing mixed-integer programming, and then selected the best option based on additional metrics. To fit the metaheuristic algorithms to our problem, we use a combination of hand-tuning and meta-optimization for control parameter tuning. It is configured to run in 16 parallel deployments through the `pygmo.archipelago` class, which serves as a major contributory to the selection of `pygmo` over `scipy` implementations of metaheuristics. The results of those independent trials are merged once each CPU core has finished its calculations, and reported.

<figure id="fig:methods_flowchart" data-latex-placement="H">

<div class="figure-row-3">
    <!-- Figure 1 -->
    <figure class="sub-figure">
      <img src="../assets/pandoc_tex_to_md/flowchart_bfgs.png" id="fig:plot_a" alt="(a)">
      <figcaption>(a)</figcaption>
    </figure>
    <figure class="sub-figure">
      <img src="../assets/pandoc_tex_to_md/flowchart_jax.png" id="fig:plot_b" alt="(b)">
      <figcaption>(b)</figcaption>
    </figure>
    <figure class="sub-figure">
      <img src="../assets/pandoc_tex_to_md/flowchart_pso.png" id="fig:plot_c" alt="(c)">
      <figcaption>(c)</figcaption>
    </figure>
  </div>

<figcaption>Fig. 3.7: Comparison of methods</figcaption>
</figure>

##### <a id="sec:performance-comparison"></a>Performance Comparison

The calculation methods L-BFGS-B, JAX, and PSO are compared in Tab. <a href="#tab:crossover2" data-reference-type="ref" data-reference="tab:crossover2">3.2</a> for different colorant characterization database sizes, providing the dimensionality of the search space. The dataset slices consist of the first $n$ colorants in the combined dictionary of characterized acrylic (Tab. <a href="#tab:paintladder_acrylic" data-reference-type="ref" data-reference="tab:paintladder_acrylic">3.1</a>) and oil paints (Tab. <a href="#tab:paintladder_oil" data-reference-type="ref" data-reference="tab:paintladder_oil">B.7</a>), the total length being $n=18$.

<figure id="fig:crossover2" data-latex-placement="H">
<img src="../assets/pandoc_tex_to_md/crossover_fin.png" alt="Fig. 3.8: Wall-clock time depending on the search space dimension, as the number of colorants, of the calculation methods" />
<figcaption aria-hidden="true">Fig. 3.8: Wall-clock time depending on the search space dimension, as the number of colorants, of the calculation methods</figcaption>
</figure>

<figure id="tab:crossover2" data-latex-placement="H">
<img src="../assets/tables/tab_crossover_2.png" style="width:90.0%" alt="Tab. 3.2: Comparison of the calculation method performance given the COCO2017val derived targets with Listing [code:algorithm_performance_comparison]" />
<figcaption aria-hidden="true">Tab. 3.2: Comparison of the calculation method performance given the COCO2017val derived targets with Listing [code:algorithm_performance_comparison]</figcaption>
</figure>


To benchmark the calculation methods on a representative set of target colors, we devised a selection process, wherein we sample a large set of images, in this case the valuation subset of the Microsoft “Common Objects in Context” (MS COCO) dataset <a id="citeback-coco2017val-2"></a>[\[50\]](#ref-coco2017val), and perform color quantization to find the most representative colors across all images. The MS COCO dataset is compiled to improve general understanding of scenes for computer vision models, we assume its intrinsic diversity to mirror the expected color formulation use case <a id="citeback-Lin2014-2"></a>[\[49\]](#ref-Lin2014).

From the dataset, we sampled 25 million pixels across the 5000 images and used a median cut algorithm to calculate a palette of the 10 most representative colors as targets for the benchmark. From those targets, four are not contained in the acrylic paint gamut, which mirrors the effective sRGB gamut coverage of $\frac{64}{100}$ for the acrylic paint set.[^40]

The calculation methods “JAX” and “L-BFGS-B+AD” relying on JIT-compiled components need extra attention, because the measured wall-clock time per target is skewed by either initialization, including hardware pre-allocation, tracing, compilation and caching, or a change in input dimensions that causes recompilation in later calls. With a so-called warm-up call, we run the methods with a placeholder target and only then benchmark the JIT-compiled functions with our targets, thereby excluding the initialization latency <a id="citeback-Sapunov2024-8"></a>[\[27, p. 122\]](#ref-Sapunov2024). For the “JAX” method, the process variability metric compiles a jitted `jax.vmap()` depending on the number of suitable colorant combinations found during the optimization, which can not be pre-compiled as that input size is unknown at execution start, and is therefore included in the benchmarked wall-time. The JAX method offers greatly improved wall-clock time while maintaining accuracy, we consider it the best method as long as $n$ remains small enough, as not to cause a wall-time crossover with the PSO method, in which case the latter may become the more practical option.

#### <a id="sec:metameric-indexing-color-inconstancy-indexing-and-process-variability-metric"></a>Metameric Indexing, Color Inconstancy Indexing and Process Variability Metric

The metameric and color inconstancy indices are implemented as described in Section <a href="#sec:color_difference" data-reference-type="ref" data-reference="sec:color_difference">2.1.3</a>. The process variability uses the Monte Carlo method to estimate the colorimetric impact of the expectable error due to the weighing scale’s uncertainty whereby the optimal mixtures found are compounded with noise of a magnitude determined by the user provided scale uncertainty.[^41] For the JAX method, the automatic vectorization is also used for the Monte Carlo simulation during process variability evaluation, resulting in improved wall time. In fact, we stack two `jax.vmap()` transformations, one is created to map the selected number of trials per viable solution, and the second to vectorize those `jax.vmap()` instances for faster execution of all viable solutions at once. The specified absolute weighing error results in different color difference outcomes depending on the colorants and their fractional concentrations within the mixture. They are ranked accordingly.

#### <a id="sec:gloss-simulation"></a>Gloss Simulation

Fine art paintings are customarily protected through the addition of a picture varnish coating above the paint layers. The resulting change of optical properties demands a revised optical model, if the mixtures are to be formulated to match the target values only once a specified varnish film is applied. Berns and de la Rie derived an optical model for varnished paintings, the computational analysis of which revealed that, moreso that the RI of the added varnish layer, the change in surface smoothness is responsible for the change in color appearance <a id="citeback-Berns2003-1"></a>[\[54\]](#ref-Berns2003). Thus, by removing the first surface reflection, the diffuse angle appearance of a varnished surface can be approximated. An ideal varnish exhibits complete transmittance and an RI equal to that of the paint binder; this special case of the optical varnish model reduces to the Saunderson correction formula. Hence, the varnish can be simulated by adjusting the term $K_{inst}$ of the Saunderson correction for the formulation step, by effectively matching the target color coordinate to a mixture viewed at without including the specular flux, by matching closer to the SPEX measurement representation. We found $K_{inst} = 0.7$ to be a reasonable starting value to approximate the real world appearance, even without a varnish, since paints are glossy to a certain extent. In Fig. <a href="#fig:gamut_varnish" data-reference-type="ref" data-reference="fig:gamut_varnish">8.3</a>, the gamut expansion for darker colors when varnishing a painting becomes apparent, when compared to Fig. <a href="#fig:gamut" data-reference-type="ref" data-reference="fig:gamut">3.5</a>; the coverage increases from roughly $32.6\%$ to $47.2\%$ when using $K_{inst} = 0$.

### <a id="sec:reference-image-preparation"></a>3.4 Reference Image Preparation

Up to this point, the system is capable of processing any sRGB or CIE XYZ color specification as target value for color formulation, but to complete the proposed system in Fig. <a href="#fig:main" data-reference-type="ref" data-reference="fig:main">1.1</a> we need to determine the most suitable selection of targets for a given digital reference image in an additional processing step. While this step is not mandatory for color formulation, it allows for a more practical application of the system considering the stated premise, its use as tool for users to recreate colors from digital images.

The acceptable amount of quantization error caused by indexing an image’s colormap is difficult to codify, because it depends on what it depicts; certain objects are more tolerant to misrepresentation. Additionally, there are practical constraints where the shape of a color’s area in the indexed image has to abide by the limitations of depositing the paint by means of a brush. A GUI application allows interactive refinement and evaluation, hence it is selected for this formulation system component over a human-out-of-the-loop implementation of a color quantization algorithm. For this purpose, we implement a plug-in for the *GNU Image Manipulation Program 3* (GIMP3) called `outlined3` that can be used to automate the outline generation, as well as the color palette export, by combining GIMP3’s built-in API functions with additional image processing in `python` using the OpenCV (Open Source Computer Vision) and NumPy packages.[^42] The user specifies the color map size and a filter specification, as seen in Fig. <a href="#fig:outlined3_gui" data-reference-type="ref" data-reference="fig:outlined3_gui">B.4</a>. The specific color quantization method used to create indexed images in GIMP3 utilizes the median-cut approach introduced in Section <a href="#sec:theory_optimization" data-reference-type="ref" data-reference="sec:theory_optimization">2.3</a>. The GIMP3 implementation differs from the original algorithm in that it uses a box-cut quantizer that splits in CIELAB space based on a box axis’ amount of perceptual error rather than its length. The representative color calculated for a final box is not the average of its constituents, but the mean weighted by a color’s pixel count <a id="citeback-GIMP2025-1"></a>[\[55\]](#ref-GIMP2025).[^43] To exemplify this process, Fig. <a href="#fig:Pexels2019" data-reference-type="ref" data-reference="fig:Pexels2019">3.9</a> shows how an original image is altered by quantizing the bitmap values, effectively creating the optimal selection of colors amounting to the user-defined count with shapes mediated by the strength of successive filters. Color indexes, associated pixel counts, and the color coordinates are extracted from the color map and printed as lists of values to be used as input for the color formulation function. For most reference images, morphological transformations are required to filter fine noise and small holes, as those are not physically paintable. The kernel blur factor determines the area considered by the blur operation. The quantized image (Fig. <a href="#fig:Pexels2019_indexed" data-reference-type="ref" data-reference="fig:Pexels2019_indexed">3.9b</a>), filtered image (Fig. <a href="#fig:Pexels2019_filtered" data-reference-type="ref" data-reference="fig:Pexels2019_filtered">3.9c</a>), its outline, a color map legend, as well as the index associated with each area’s contained color, are stored in separate layers (Fig. <a href="#fig:Pexels2019_4" data-reference-type="ref" data-reference="fig:Pexels2019_4">3.9d</a>–<a href="#fig:Pexels2019_6" data-reference-type="ref" data-reference="fig:Pexels2019_6">3.9f</a>) and can be used as reference for the physical inpainting.[^44] To assess the overall quality of image reproduction, we calculate the mean color difference between the original image and the quantized image before morphological transformations, and the color difference introduced with the further smoothing steps.[^45]

<figure id="fig:Pexels2019" data-latex-placement="H" class="figure-container">
  <div class="figure-grid-3x3">
    <!-- Row 1 -->
    <figure class="sub-item">
      <img src="../assets/layers_batcher/01_overview_image.jpg" id="fig:sub1" alt="(a)">
      <figcaption>(a) Original Image <a id="citeback-Pexels2019-1"></a><a href="#ref-Pexels2019">[60]</a></figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/layers_batcher/Quantized_Result.jpg" id="fig:Pexels2019_indexed" alt="(b)">
      <figcaption>(b) Quantized Image</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/layers_batcher/Filtered_Colors.jpg" id="fig:Pexels2019_filtered" alt="(c)">
      <figcaption>(c) Filtered Image</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/layers_batcher/Smoothed_Outlines.jpg" id="fig:sub4" alt="(d)">
      <figcaption>(d) Outline of the filtered image</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/layers_batcher/Paint_Labels.jpg" id="fig:sub5" alt="(e)">
      <figcaption>(e) Labels with transparent background</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/layers_batcher/Color_Palette_Legend.jpg" id="fig:sub6" alt="(f)">
      <figcaption>(f) Legend with transparent background</figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/layers_batcher/Quantization_Error_Mean_DE00_2.jpg" id="fig:sub7" alt="(g)">
      <figcaption class="arithmatex">(g) Original to quantized: <span class="arithmatex">\(\Delta E_{00} = 2.75\)</span></figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/layers_batcher/Smoothing_Loss_Mean_DE00_1.jpg" id="fig:sub8" alt="(h)">
      <figcaption class="arithmatex">(h) Quantized to filtered: <span class="arithmatex">\(\Delta E_{00} = 1.40\)</span></figcaption>
    </figure>
    <figure class="sub-item">
      <img src="../assets/layers_batcher/Original_to_Smoothed_Image_Mean_DE00_3.jpg" id="fig:sub9" alt="(i)">
      <figcaption class="arithmatex">(i) Original to filtered: <span class="arithmatex">\(\Delta E_{00} = 3.09\)</span></figcaption>
    </figure>
  </div>

  <!-- Shared main figure caption -->
  <figcaption>Fig. 3.9: Reference image processing given a color map size of nine colors and a kernel blur factor of 15.</figcaption>
</figure>


## <a id="sec:evaluation"></a>4 Evaluation

The calculated results attempt to predict the visual appearance of an opaque mixture of paints. The accuracy of the results depends on the quality of the initial measurements, the software optimizations, and limits of the Saunderson–Kubelka–Munk model, and its correct implementation. The evaluation step gives insight into the reliability of the software function’s output.

### <a id="sec:error_analysis"></a>4.1 Error Analysis

The color difference between the intended color and its mixed formulation is caused by the bias and uncertainty contributors in Fig. <a href="#fig:verification_error" data-reference-type="ref" data-reference="fig:verification_error">4.1</a>. The impact of these errors will be tested in Section <a href="#sec:verification_accuracy_of_results" data-reference-type="ref" data-reference="sec:verification_accuracy_of_results">4.2</a> by quantifying the color difference for formulated samples. The weighing and spectrophotometer error occur twice, once during reference measurement creation, and a second time when mixing the calculated formulation for the target color. Since these errors depend on the specific mixtures created, they are not the same in both instances.

<figure id="fig:verification_error" data-latex-placement="h">
<img src="../assets/pandoc_tex_to_md/error_sources.png" alt="Fig. 4.1: Chart of uncertainty contributors" />
<figcaption aria-hidden="true">Fig. 4.1: Chart of uncertainty contributors</figcaption>
</figure>

#### <a id="sec:weighing-error"></a>Weighing Error

To quantify the scale uncertainty, we state the weighing process’ equation $y = (dx + b + v) \pm U$, where the indication $y$ for true weight $x$ is determined by the sensitivity $d=1\,\mathrm{mg}$, the offset caused by linearity $v$, the zero offset $b$ and the undetermined measurement uncertainty $U$ we are trying to identify <a id="citeback-Miller2002-1"></a>[\[56\]](#ref-Miller2002). Using a rectangular distribution, to evaluate the Type B standard uncertainty of the sensitivity error, we find that $u_{\text{sensitivity}} = \frac{d/2}{\sqrt{3}} = 2.8867\times 10^{-4}$.

Crucially, we are not interested in the accuracy of absolute weight indicated, but in the ratio of two measurements under the same conditions. Thus, any systematic calibration error, caused by calibration standard weights, is not relevant assuming the systematic error does not change between measurements. Further, linearity error becomes negligible as the change in linearity offset between measurements approaches zero for sufficiently small weighing ranges and constant zero offset is assured by using the tare function between every measurement, assuming the weighing drift remains small enough. The undetermined measurement uncertainty $U$ includes environmental factors and procedural variance of the weighing process, both of which should be kept as stable as possible between all measurements. By considering the load’s placement, size, temperature and unintended weight added through air drafts, the scale’s levelness, temperature and settings, only the scale repeatability error remains.

The repeatability is evaluated in the typical loading range for this application through three trials of 30 measurements, recorded once the indication remains steady for more than 5 seconds. The mean and standard deviations were $66.933 \pm 0.573 \,\mathrm{mg}$, $1616.03 \pm 0.684 \,\mathrm{mg}$, and $3054.23 \pm 0.761 \,\mathrm{mg}$.[^46] Using the overall uncertainty as the root sum squared (RSS) of repeatability and sensitivity uncertainties, we create a Monte Carlo simulation to approximate the change in reflectance factor values caused by this standard deviation of absolute weight to be able to compare it to other uncertainty contributors. We apply the noise as a normal distribution to the target values of the measurements used for colorant characterization and recalculate the mixtures’ spectral reflectance. To simplify this, we select an absolute error value of $0.75\,\mathrm{mg}$, and find $-5.626\times 10^{-5} \pm 4.651\times 10^{-3}$ for a mixture weight of $400\,\mathrm{mg}$ and the given dataset of acrylic paints.[^47]

#### <a id="sec:spectrophotometer-error"></a>Spectrophotometer Error

<figure id="fig:patch_irl">
<img src="../assets/pandoc_tex_to_md/patch_irl.jpg" alt="Fig. 4.2: Paint patch surface" />
<figcaption aria-hidden="true">Fig. 4.2: Paint patch surface</figcaption>
</figure>

Based on 5 measurement trials of the characterization patches used for generating the colorant characterization dataset used in Section <a href="#sec:verification_accuracy_of_results" data-reference-type="ref" data-reference="sec:verification_accuracy_of_results">4.2</a> to verify the formulation performance, we uncovered a heteroscedastic relationship between mean value and its SD, as seen in Fig. <a href="#fig:gof" data-reference-type="ref" data-reference="fig:gof">4.3</a>. Using only 5 data points per cell carries a lot of uncertainty, we therefore use a linear function to model this effect while increasing the number $n$ of measurements the SD metric is derived from.[^48] Causes of measurement bias include stray light due to uneven surfaces, instrument nonlinearities like wavelength and reflectance magnitude dependant error components, as described in Section <a href="#sec:theory_error_analysis" data-reference-type="ref" data-reference="sec:theory_error_analysis">2.4</a>, and surface impurities. The magnified paint patch surface in Fig. <a href="#fig:patch_irl" data-reference-type="ref" data-reference="fig:patch_irl">4.2</a> exhibits typical physical error contributors including lumps, holes and trapped fibers.

<figure id="fig:gof" data-latex-placement="H">
<img src="../assets/pandoc_tex_to_md/sample_plot_hetero.png" style="width:100.0%" alt="image" />
<figcaption>Fig. 4.3: A cell’s mean value and its standard deviation show a characteristic relationship</figcaption>
</figure>

#### <a id="sec:characterization-model-and-optimization-error"></a>Characterization Model and Optimization Error

The disagreement between the spectral reflectance factor prediction via the colorant characterization database and the measurements may have model error as a significant uncertainty contributor. The model is useful because it can be used to extrapolate color formulation outcomes from the measurements of a target population subgroup, this inevitably introduces selection bias. Therefore, the measurement composition should reflect the typical use-case of the model. The selection bias also impacts the cogency of spectral residuals as a model performance metric, since introducing more measurement data broadens the scope.

The chosen tint ladder approach is suitable to formulate a wide range of colors that use white as its main component, prevalent in paintings of realistic daylight scenes, but shows decreased accuracy for mixtures where the tint is not present. To exemplify this, we added a mixture of two colorants to the input dataset, where masstone is mixed with 1% Ivory Black. When calculating the RMSE between colorant dataset prediction and the measurements, as seen in Tab. <a href="#tab:ksdict_rmse" data-reference-type="ref" data-reference="tab:ksdict_rmse">4.1</a>, we observe that the RMSE is higher when applying the colorant dataset generated without the additional black tint measurement, referred to as CB, to the full measurement dataset. As to be expected, the lowest RMSE is observed where optimization and measurement dataset match. The RMSE also increases if the amount of measurements for the tint ladder is decreased. More patches per colorant result in a more certain representation of its true properties, since the optimization is constrained by more samples.[^49] We use a secondary set of paint patches, all of which are not part of the primary patches the colorant characterization dataset is based on. As these primary patches consist of paint ladders that take the path from its masstone towards the titanium white tint in color space, the secondary patches are ladders of two roughly complementary colorants in order to offer combinations with little overlap to the primary patches. Additionally, the same combinations are recreated by adding 50% titanium white to create lighter colors and also covering mixtures including three paints. All combinations are tabulated in Tab. <a href="#tab:verification_paintladder_acrylic" data-reference-type="ref" data-reference="tab:verification_paintladder_acrylic">B.8</a>. Including CB improves the match in general, and particularly for mixtures without white tint.

<figure id="fig:sample_plot_hetero_residuals" data-latex-placement="H">
<p><img src="../assets/pandoc_tex_to_md/sample_plot_hetero_residuals.png" alt="image" /><a id="fig:sample_plot_hetero_residuals"></a><span id="fig:sample_plot_hetero_residuals" data-label="fig:sample_plot_hetero_residuals"></span></p>
<figcaption>Fig. 4.4: Model residuals for “primary meas. excl. CB”</figcaption>
</figure>


<figure id="tab:ksdict_rmse" data-latex-placement="H">
  <img src="../assets/tables/tab_4_1.png" alt="image" />
<figcaption>Tab. 4.1: Comparisons between colorant datasets and physical measurements</figcaption>
</figure>

Given the combined uncertainty $\sigma_{\text{combined}} = \sqrt{\sigma^2_\text{scale} + \sigma^2_\text{SPM}}$ and the degrees of freedom $\nu$ we can calculate the goodness of the fit for a colorant characterization dataset, for example “`KS_dict` excl. CB” for “primary meas. excl. CB”. By using the linear model for the spectrophotometer error, the reduced chi-squared metric changes from $\chi_\nu^2 = 4.3455$ for the raw data, to $\chi_\nu^2 = 4.5446$.[^50] From these values, we can conclude that not all error sources have been correctly identified, we have under-fit the model, or both. We see from color difference evaluations in Section <a href="#sec:verification_accuracy_of_results" data-reference-type="ref" data-reference="sec:verification_accuracy_of_results">4.2</a>, that this amount of mismatch is undesirable, but acceptable.

#### <a id="sec:formulation-and-color-difference-error"></a>Formulation and Color Difference Error

With the colorants characterized, finding a matching combination of colorants is not associated with perceptually meaningful error, if a metameric match is found. If the paint dataset does not include the primaries required to recreate a color, no metameric match can be found and a color difference self-evidently remains. If possible, the formulation optimization reduces the color difference to a user-provided tolerance level and does not contribute to color difference beyond that. Spectral residuals are not a meaningful metric for this application, as no reference spectrum exists, therefore we need to use color difference metrics. Also note, that the true color difference depends on the accuracy of the difference metric.

### <a id="sec:verification_accuracy_of_results"></a>4.2 Comparison with Other Color Mixing Systems

In addition to our color formulation system, also referred to as *PaintMixer* hereafter, we score the performance of two additional systems. These two, namely *SensualLogic*[^51] and *TryColors*, were selected as they are the only offerings we are aware of that appear to use the two-constant Kubelka-Munk model and have the option to specify the exact paints we used for characterization, shown in Tab. <a href="#tab:acrylics_technical_data" data-reference-type="ref" data-reference="tab:acrylics_technical_data">B.5</a> <a id="citeback-sensuallogic-1"></a>[\[58\]](#ref-sensuallogic), <a id="citeback-TryColorsDevelopers2026-1"></a>[\[59\]](#ref-TryColorsDevelopers2026).

Using the representative targets derived for the performance comparison in Section <a href="#sec:implementation_formulation" data-reference-type="ref" data-reference="sec:implementation_formulation">3.3</a>, we attain the recipes for all three systems and convert them into ratios of weight, so that we can weigh them consistently to a cumulative mixture weight of 1 gram per patch. Whereas we can batch process the target values with *PaintMixer*’s `calc_results_unmix()` function[^52], *SensualLogic*’s and *TryColors*’ results are requested one-by-one via the respective website. The recipes returned by *PaintMixer* are given in Tab. <a href="#tab:verification_cocoCB_weight" data-reference-type="ref" data-reference="tab:verification_cocoCB_weight">B.10</a>, by *SensualLogic* in Tab. <a href="#tab:verification_sl_coco_weight" data-reference-type="ref" data-reference="tab:verification_sl_coco_weight">B.12</a>, and by *TryColors* in Tab. <a href="#tab:verification_tc_coco_weight" data-reference-type="ref" data-reference="tab:verification_tc_coco_weight">B.11</a>. From each sufficiently cured patch, a spectrophotometric measurement is taken.

Whether *PaintMixer* is on par with its two commercial alternatives, is answered by conducting a Friedman test with pairwise analysis based on the color differences produced by each system’s recipes. Based on the mean measured results, shown in Tab. <a href="#tab:eval_colordifferencepertarget" data-reference-type="ref" data-reference="tab:eval_colordifferencepertarget">4.2</a>, the Friedman test returns a p-value of $0.0007$. The post-hoc pairwise analysis around *PaintMixer* results in a p-value of $0.0039$ for *SensualLogic* and of $0.002$ for *TryColors* using the Wilcoxon signed-rank test <a id="citeback-Virtanen2020-4"></a>[\[35, p. v1.14.1\]](#ref-Virtanen2020). We deem these values significant and thereby confirm that *PaintMixer* outperforms its alternatives in this specific investigation.[^53]

<figure id="tab:eval_colordifferencepertarget" data-latex-placement="H">
  <img src="../assets/tables/tab_4_2.png" alt="image" />
<figcaption class="arithmatex">Tab. 4.2: Color differences in <span class="arithmatex">\(\Delta E_{00}\)</span> for formulation system results comparison (lower is better)</figcaption>
</figure>

This decisive ranking likely has various causes. For one, it is worth to point out, that by using our own reflectance factor measurements, the potential inconsistencies in the manufactured paint’s optical properties across production batches are removed, which is not the case in formulation systems that provide datasets and do not allow custom measurement data ingest, such as *SensualLogic* and *TryColors*. Further, both of those use suboptimal color difference metrics; *SensualLogic* reports in $\Delta E_{94}$[^54] and *TryColors* uses a non-standard spectral similarity metric. The solution ranking is not known for either, they may not select a solution candidate by minimized process variability resulting in increased bias and uncertainty. For *TryColors*, it is not possible to specify a reference illuminant. Not least, each patch has only been weighed, and its reflectance measured, once, so the statistical power is limited.

In addition, given the baseline color differences caused by out-of-gamut targets as stated in Tab. <a href="#tab:verification_cocoCB_weight" data-reference-type="ref" data-reference="tab:verification_cocoCB_weight">B.10</a> for *PaintMixer*, we can also report *PaintMixer*’s excess color difference as $\Delta E_{\text{00}} = 1.661\pm0.869$.[^55] With that, we can expect its formulation recipes to be barely perceptually distinguishable from the average target specification, as long as it is not out-of-gamut.

## <a id="sec:conclusion"></a>5 Conclusion

### <a id="sec:results"></a>Results

In this work, we presented an implementation of a color formulation system based on the two-constant Saunderson–Kubelka–Munk model for turbid artist’s paints. Through evaluation of the color matching performance, we concluded that the formulation system is suitable for its intended task of finding possible colorant combinations and returning the best match based on MI, CII and PV metrics. This is practically impossible with a manual mix and match method. This software implementation does not rely on proprietary components.

Regarding measurements, we found that using a two-tone background to visually evaluate opacity of the paint film is required. A palette knife can be used instead of dedicated coating applicators to accomplish a flat and opaque paint layer.

For colorant characterization, we found the L-BFGS-B algorithm is suitable to minimize RMSE between measured and calculated spectral distributions for the colorants used. The selection of paint patches used as basis for characterization has been shown to impact the performance, where mixing targets more closely aligned with the patch selection experience a better match. By visualization of the colorant dataset gamut and the sRGB color space, we found only partial overlap, confirming that a metameric match does not exist for all colorimetric targets given our sample paint set.

Using a local, gradient-based deterministic solver on all valid colorant combinations is a suitable option, if the algorithm has access to gradient information, is vectorized and hardware optimized, so that the dimensionality becomes a non-issue for practical colorant set sizes. We found that the PSO metaheuristic, once parameterized to fit the color mixing problem, is a valid option to compute color matches between paints and a colorimetric target for extensive colorant set sizes.

During evaluation, we found a method to compare error contribution between the spectrophotometer and the scale by using a Monte-Carlo simulation to convert scale repeatability error to expected spectral distribution error. In this case, the weighing instrument had a larger impact on uncertainty than the spectrophotometer, informing future patch creation and applicability of the system to a given color reproduction task. In a comparative test, the implemented system was shown to outperform commercial alternatives under the given conditions.

### <a id="sec:remaining-issues-and-future-research"></a>Remaining Issues and Future Research

A fundamental problem for performance evaluation is the labor-intensive task of mixing validation patches at large numbers. While it confirms the usefulness of color formulation systems, tools to reduce time and paint expenditure, measuring its accuracy requires exactly that which it attempts to minimize.

It is difficult to validate the colorant characterization conclusively, because the uncertainty of the weighing system would require heavier mixtures that limit error caused by weighing to a minimum. By balancing budget constraints and accuracy, the paint patches used for colorant characterization in this project should have weighed more to better isolate other potential contributors. The patch area should have been increased to allow separate measurements on both shades of the two-tone background. Averaging across multiple measurements could decrease input uncertainty to a point where further effects, like the wavelength dependence of the Saunderson coefficients or the impact of using the simplified two-constant model as compared to a many-flux approach and more comprehensive color appearance models, can be investigated with more clarity.

We used a line-search based local deterministic algorithm to formulate the color recipes, trust-region methods could present an alternative approach. Both of these optimizer paradigms can not guarantee global optimality. Using a mixed-integer nonlinear programming problem (MINLP) solver, with the ability to accumulate a solution pool, could be explored to proof the comprehensiveness of our approaches.

We implemented an experimental calculation method based on whether a target coordinate is contained in the paint set gamut or not, referred to as “pre-filtered L-BFGS-B” and run with the keyword argument `BFGS_filtered=True` in Listings <a href="#code:algorithm_performance_comparison" data-reference-type="ref" data-reference="code:algorithm_performance_comparison">B.8</a> and <a href="#code:calc_results_unmix" data-reference-type="ref" data-reference="code:calc_results_unmix">B.7</a>. And while, after calculating the convex hull for each colorant combination, this approach just about halved the wall-clock time with identical performance to the “L-BFGS-B” method, as checking a target coordinate’s hull inclusion is faster than the concentration optimization, it is outperformed by the “JAX” method and therefore relegated. Future research could examine if this geometric approach can be used to improve the “JAX” method further.

Future research could evaluate alternative approaches to contact spectrophotometry for colorant characterization, including spectral imaging and measurements based on color calibrated photographs of paint ladders, to reduce equipment-related barriers to entry for casual users and large colorant collections.

## <a id="sec:appendix"></a>B Appendix

### <a id="sec:equipment-technical-data"></a>B.1 Equipment Technical Data


<figure id="tab:scale_technical_data" data-latex-placement="H">
<img src="../assets/tables/tab_b1.png" alt="Tab. B.1" />
<figcaption aria-hidden="true">Tab. B.1: Weighing scale technical data  <a id="citeback-GG2025-1"></a><a href="#ref-GG2025">[45]</a></figcaption>
</figure>




<figure id="tab:spreadsheet_input_format" data-latex-placement="H">
<img src="../assets/tables/tab_b2.png" alt="Tab. B.2" />
<figcaption aria-hidden="true">Tab. B.2: Spectrophotometer technical data <a id="citeback-variableinc2025-1"></a><a href="#ref-variableinc2025">[46]</a></figcaption>
</figure>

<figure id="tab:acrylics_technical_data" data-latex-placement="H">
<img src="../assets/tables/tab_b5b.png" alt="Tab. B.5" />
<figcaption aria-hidden="true">Tab. B.3: Winsor & Newton Artist’s Oils paints information <a id="citeback-wn_wn_oil-1"></a><a href="#ref-wn_wn_oil">[61]</a></figcaption>
</figure>

<figure id="tab:acrylics_technical_data" data-latex-placement="H">
<img src="../assets/tables/tab_b5.png" alt="Tab. B.5" />
<figcaption aria-hidden="true">Tab. B.5: Winsor & Newton Professional Acrylics paints information <a id="citeback-wn_acrylic-1"></a><a href="#ref-wn_acrylic">[62]</a></figcaption>
</figure>





### <a id="sec:appendix_colorant_characterization"></a>B.2 Additional Colorant Characterization Charts and Data

We created a measurement dataset for oil paints to verify that the implementation also works for oil paints and pigments outside the acrylic dataset.

<figure id="fig:patches_oil_v2" data-latex-placement="H">
<img src="../assets/pandoc_tex_to_md/patches_oil_v2.jpg" alt="Fig. B.1: Oil paint ladders" />
<figcaption aria-hidden="true">Fig. B.1: Oil paint ladders</figcaption>
</figure>

<figure id="tab:paintladder_oil" data-latex-placement="H">
<img src="../assets/tables/tab_paintladder_oil.png" alt="Tab. B.7: Grid of paint mixtures used for colorant characterization of oil paints (in percent of weight)" />
<figcaption aria-hidden="true">Tab. B.7: Grid of paint mixtures used for colorant characterization of oil paints (in percent of weight)</figcaption>
</figure>

<figure id="fig:validation_patches" data-latex-placement="H">
<img src="../assets/pandoc_tex_to_md/patches_validation2.jpg" alt="Fig. B.2: Grid of paint patches to evaluate the colorant characterization of the acrylic dataset" />
<figcaption aria-hidden="true">Fig. B.2: Grid of paint patches to evaluate the colorant characterization of the acrylic dataset</figcaption>
</figure>

<figure id="tab:verification_paintladder_acrylic" data-latex-placement="H">
<img src="../assets/tables/tab_b8.png" alt="Tab. B.8" />
<figcaption aria-hidden="true">Tab. B.8: Grid of paint mixtures to evaluate the colorant characterization of the acrylic dataset (in percent of weight)</figcaption>
</figure>

<figure id="tab:spreadsheet_input_format" data-latex-placement="H">
<img src="../assets/tables/tab_b9.png" alt="Tab. B.9" />
<figcaption aria-hidden="true">Tab. B.9: Format of the physical measurement input spreadsheet format</figcaption>
</figure>

### <a id="sec:formulation_recipes"></a>B.3 Supplementary Figures and Tables

<figure id="tab:verification_cocoCB_weight" data-latex-placement="H">
<img src="../assets/tables/tab_b10.png" alt="Tab. B.10" />
<figcaption aria-hidden="true">Tab. B.10: Solution recipes for the COCO2017val top 10 values using the acrylic paint set in reference to D50 illuminant with CB characterization with PaintMixer</figcaption>
</figure>


<figure id="tab:verification_tc_coco_weight" data-latex-placement="H">
<img src="../assets/tables/tab_b11.png" alt="Tab. B.11" />
<figcaption aria-hidden="true">Tab. B.11: Solution recipes for the COCO2017val top 10 values using the acrylic paint set with TryColors</figcaption>
</figure>

<figure id="tab:verification_sl_coco_weight" data-latex-placement="H">
<img src="../assets/tables/tab_b12.png" alt="Tab. B.12" />
<figcaption aria-hidden="true">Tab. B.12: Solution recipes for the COCO2017val top 10 values; using acrylic paint set and D50 illuminant with SensualLogic</figcaption>
</figure>


<figure id="fig:gamut_varnish" data-latex-placement="H">
<img src="../assets/pandoc_tex_to_md/alphashape_2_2.png" style="width:100.0%" alt="Fig. B.3" />
<figcaption>Fig. B.3: Approximate gamut of the acrylic paint dataset in CIELAB with varnish by setting <span class="arithmatex">\(K_{\text{inst}} = 0\)</span> (black area) and the sRGB color space (gray area)</figcaption>
</figure>

### <a id="sec:gimp_setup"></a>8.4 Reference Image Processing Plug-in

<figure id="fig:outlined3_gui">
<img src="../assets/pandoc_tex_to_md/GUI.png" alt="Fig. B.4: Plug-in GUI" />
<figcaption aria-hidden="true">Fig. 8.4: Plug-in GUI</figcaption>
</figure>

To install this plug-in, first install the required packages with `sudo apt install python3-pip` and `python3 -m pip install opencv-python --target="$HOME/.config/GIMP/3.0/plug-ins/outlined3/deps" --break-system-packages`. Then place the plug-in module from `./paintmixer/paintmixer_data/helper_scripts/outlined3.py` into the adequate location `~/.config/GIMP/3.0/plug-ins/outlined3/outlined3.py`.

### <a id="sec:paintmixerpackage-documentation"></a>B.5 PaintMixerPackage Documentation

#### <a id="sec:package-overview"></a>Package Overview

This project provides a color formulation system for artist’s paints by implementing the two-constant Saunderson–Kubelka–Munk model. Each package module and function is documented by its docstring.

**AI Tool Usage Disclaimer:** In part, AI-based tools were used to assist during the implementation of this codebase for occasional debugging and questions related to basic syntax and usage of native and third-party functions. AI was used to create boilerplate docstrings from the type hints. All code has been reviewed, and tested line-by-line by the author. The author considers this usage as minor, similar to using package documentation.

<figure id="fig:pm_dir_overview" data-latex-placement="h">
<img src="../assets/tables/fig_b5.png" style="width:100.0%"  alt="Fig. B.5" />
<figcaption>Fig. B.5: Overview of the package’s file structure</figcaption>
</figure>

##### <a id="sec:initialize-the-virtual-environment-gnulinux"></a>Initialize the Virtual Environment (GNU/Linux)

With `python3 -m venv ~/.venvs/venv_paintmixerpackage`, there is one way to create a virtual environment. After activating it with `source ~/.venvs/venv_paintmixerpackage/bin/activate` you can use `pip` to install packages, as in `pip install <package name>`. You can use `pip list` to get a list of all installed packages in the environment. You can deactivate the `venv` with the command `deactivate`.

##### <a id="sec:how-to-build-the-package-locally-for-testing-and-development"></a>How to Build the Package Locally for Testing and Development?

Within the activated `venv`, navigate to the package root folder (where `pyproject.toml` is located), and execute `pip install -e ".[full]"`. You can repeat this process when you want to update the package; the previously installed package versions will be overwritten. Now, you should be able to use the software as a package. You can execute the unit tests with `python paintmixer_tests/paintmixer_test.py` from the package root within the `venv`.

The unit test matches for a system using OpenBLAS on a Skylake-X processor architecture, determined by using `OPENBLAS_VERBOSE=2 python -c "import numpy; numpy.dot(numpy.zeros(2), numpy.zeros(2))"` in bash, and AVX-512 instruction set, which should appear in the return value of `import numpy; numpy.show_config()` within the python environment. Using different hardware can result in slightly different results and cause a unit test failure.

This project redistributes software from third parties; install the `pip-licenses` package and use `pip-licenses --format=plain-vertical --with-license-file --no-license-path --output-file=NOTICE` to generate the required notice.

#### <a id="sec:appendix_package_usage"></a>Basic Package Usage

After installing the package, you can calculate the optimal colorant concentrations for specified sRGB target values based on the measurements provided as package data with the commands in Listing <a href="#code:pm_usage" data-reference-type="ref" data-reference="code:pm_usage">B.1</a>.

```
from paintmixer.characterization import generate_KS_dict
from paintmixer.unmix import calc_results_unmix
from importlib import resources
data_resource = str(resources.files("paintmixer").joinpath("paintmixer_data/Winsor_and_Newton_Professional_Acrylics.csv"))

KS_dict = generate_KS_dict(meas_path=data_resource,
                          white_name="Titanium_White",
                          black_name="Ivory_Black", 
                          save_dict=False,
                          visualize=False)

target_hex_list = ["#8594b1","#909db7","#93a4b3","#a2a4b8","#a4b1b4","#b1afb9","#b3bcb9","#c3bdc2","#bbc7b8"]
df_results, results_txt = calc_results_unmix(target_hex_list=target_hex_list, 
                                            KS_dict=KS_dict,
                                            pixel_count_list=([2000000] * len(target_hex_list)), 
                                            illuminant="D50",
                                            reference_name="Name_Painting_mountain",  
                                            material="Acrylic",
                                            total_pixels=4724*3543, 
                                            canvas_size_cm2=30*40,
                                            DE00_tolerance=0.01,
                                            calc_method="JAX",
                                            scale_error_in_gram=0.00075)
                                            
print(results_txt)
```
<figure id="code:pm_usage">
  <figcaption class="arithmatex">
    <strong>Listing B.1:</strong> Basic example of package usage.
  </figcaption>
</figure>



If you want to use your own measurements, you may use a path to your local files instead of package resources.

If you want to use a colorant characterization database you had previously saved, you can use `load_KS_dict(dict_path="<PATH>")`.

#### <a id="sec:function-calls-for-reproducibility"></a>Function Calls for Reproducibility

The following assumes your working directory is at the package root; otherwise adjust the paths accordingly.

```
from paintmixer import *
KS_dict = generate_KS_dict(meas_path="paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics.csv",
                            white_name="Titanium_White",
                            black_name="Ivory_Black", 
                            save_dict=True,
                            visualize=True)
```
<figure id="code:generate_KS_dict">
  <figcaption class="arithmatex">
    <strong>Listing B.2:</strong> Execution parameters and entry-point function to generate the colorant characterizations.
  </figcaption>
</figure>


```
from paintmixer import *
repeatability_scale(repeatability_scale_b1)
repeatability_scale(repeatability_scale_b2)
repeatability_scale(repeatability_scale_b3)
```
<figure id="code:repeatability_scale">
  <figcaption class="arithmatex">
    <strong>Listing B.3:</strong> Execution parameters and entry-point function to evaluate the scale repeatability error
  </figcaption>
</figure>



```
from paintmixer import *
KS_dict = load_KS_dict(dict_path='paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics_KS_dict.pkl')
spectral_error_by_scale_error(pd.read_csv("paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics.csv") , KS_dict, 0.4, 0.00075, "Titanium_White")
```
<figure id="code:spectral_error_by_scale_error">
  <figcaption class="arithmatex">
    <strong>Listing B.4:</strong> Execution parameters and entry-point function to evaluate the scale repeatability error
  </figcaption>
</figure>

```
from paintmixer import *
# Uses the kwarg includeCB=True during KS_dict generation for the _includeCB.pkl
KS_dict = load_KS_dict(dict_path='paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics_KS_dict.pkl')
KS_dict_CB = load_KS_dict(dict_path='paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics_KS_dict_includeCB.pkl')
dicts = [KS_dict] * 5 + [KS_dict_CB] * 5
meas_paths = np.tile(["paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics.csv", "paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics.csv", "paintmixer/paintmixer_data/acrylic_eval_dict_performance.csv", "paintmixer/paintmixer_data/acrylic_eval_dict_performance_dark.csv", "paintmixer/paintmixer_data/acrylic_eval_dict_performance_light.csv"],2) # repeat array with tile
exclude_blacks = np.tile([True] + [False]*4, 2)

for i, val in enumerate(dicts):
    dataset_quality_verification(meas_path=meas_paths[i], KS_dict=val, illuminant="D65", exclude_black=exclude_blacks[i])
```
<figure id="code:dataset_quality_verification">
  <figcaption class="arithmatex">
    <strong>Listing B.5:</strong> Execution parameters and entry-point function to evaluate the scale repeatability error
  </figcaption>
</figure>


```
from paintmixer import *
meas_path = ['./paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics.csv','./paintmixer/paintmixer_data/spm_acrylic_additional_runs_for_repeatability/Winsor_and_Newton_Professional_Acrylics_run3.csv','./paintmixer/paintmixer_data/spm_acrylic_additional_runs_for_repeatability/Winsor_and_Newton_Professional_Acrylics_run4.csv','./paintmixer/paintmixer_data/spm_acrylic_additional_runs_for_repeatability/Winsor_and_Newton_Professional_Acrylics_run5.csv','./paintmixer/paintmixer_data/spm_acrylic_additional_runs_for_repeatability/Winsor_and_Newton_Professional_Acrylics_run6.csv']
plot_acrylic_analysis_chisq(file_paths= meas_path, ks_dict_path="./paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics_KS_dict.pkl", save_pdf='sample_plot_hetero.pdf')
```
<figure id="code:plot_acrylic_analysis_chisq">
  <figcaption class="arithmatex">
    <strong>Listing B.6:</strong> Execution parameters and entry-point function to evaluate the scale repeatability error
  </figcaption>
</figure>

```
from paintmixer import *
def main():
  KS_dict = load_KS_dict(dict_path='paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics_KS_dict.pkl')
  target_hex_list_coco2017val = ['#0f0b0c', '#252d2d', '#47423a', '#784d3b', '#687b74', '#878477', '#a88b6f', '#aab5b0', '#d8c4aa', '#ecede7']
  df_results, results_txt = calc_results_unmix(target_hex_list=target_hex_list_coco2017val,
                                              KS_dict=KS_dict,
                                              pixel_count_list=([2000000] * len(target_hex_list_coco2017val)), 
                                              illuminant="D50",
                                              reference_name="Name_Painting_mountain",
                                              material="Acrylic",
                                              total_pixels=4724*3543, 
                                              canvas_size_cm2=30*40,
                                              DE00_tolerance=0.01,
                                              calc_method="JAX",
                                              scale_error_in_gram=0.00075)

  return df_results, results_txt

if __name__ == "__main__":
    df_results, results_txt = main()
    print(results_txt)
```
<figure id="code:calc_results_unmix">
  <figcaption class="arithmatex">
    <strong>Listing B.7:</strong> Execution parameters and entry-point function to evaluate the scale repeatability error
  </figcaption>
</figure>


```
from paintmixer import *
def main():
    KS_dict = load_KS_dict(dict_path='paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics_KS_dict.pkl') | load_KS_dict(dict_path='paintmixer/paintmixer_data/Winsor_and_Newton_Artists_Oils_KS_dict.pkl')
    res = algorithm_performance_comparison(KS_dict=KS_dict, methods=["L-BFGS-B", "L-BFGS-B+JAC", "JAX", "PSO"])
    return res

if __name__ == "__main__":
    res = main()
```
<figure id="code:algorithm_performance_comparison">
  <figcaption class="arithmatex">
    <strong>Listing B.8:</strong> Execution parameters and entry-point function to evaluate the scale repeatability error
  </figcaption>
</figure>

```
from paintmixer import *
illuminant = "D65"
K_inst = 1 #SPIN = 1
KS_dict = load_KS_dict(dict_path='paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics_KS_dict.pkl')
print("------ Generate Points -----")
p1 = generate_sRGB_points(precision=25, illuminant=illuminant) # use recision 15 for d50 and 25 for d65 they work
p2 = generate_paintset_points(KS_dict, K_inst, illuminant)
print("------- convexhull ---------")# return convex hull volume and intersection between srgb and KS gamut
intersection_volume = get_intersection_volume(p1, p2)
hull_sRGB = ConvexHull(p1, qhull_options='QJ')
hull_paint = ConvexHull(p2, qhull_options='QJ')
print("sRGB volume (theoretical is 830k):", hull_sRGB.volume) # http://brucelindbloom.com/index.html?WorkingSpaceInfo.html
print("paintset volume:", hull_paint.volume, "k_inst:", str(K_inst))
print(f"Shared Volume: {intersection_volume}")
print("How much of sRGB is covered by the paints?:",intersection_volume/hull_sRGB.volume)# sRGB is about 35 pct of visible range itself http://brucelindbloom.com/index.html?WorkingSpaceInfo.html
print("---- Optimization Alpha ----")# find optimal alpha value for both point clouds for the alphashape
optimal_alpha_sRGB = find_optimal_alpha(p1) 
optimal_alpha_paint = find_optimal_alpha(p2)
print(f"Optimal Alpha sRGB: {optimal_alpha_sRGB}")
print(f"Optimal Alpha Paint: {optimal_alpha_paint}")
#_, _, _ = alphashape_metrics(p1, optimal_alpha_sRGB) # Verify validity via watertightness, point inclusion, volume and visual
#_, _, _ = alphashape_metrics(p2, optimal_alpha_paint)
#scene2 = plot_alpha_hull_from_points(p2, alpha=optimal_alpha_paint)
#scene1 = plot_alpha_hull_from_points(p1, alpha=optimal_alpha_sRGB)
#scene2.show()
#scene1.show()
print("---- Plot Alphashapes -----")
plot_alphashape(p1, p2, optimal_alpha_sRGB-0.1, optimal_alpha_paint, illuminant, None)# artifact for optimal alpha srgb otherwise
print("--- Alphashape Intersection ---")
calc_alphashape_intersection(p1, p2, optimal_alpha_sRGB, optimal_alpha_paint, n_samples=40000, repetitions=1)
```
<figure id="code:gamut_setup">
  <figcaption class="arithmatex">
    <strong>Listing B.9:</strong> Execution parameters and entry-point function to evaluate the scale repeatability error
  </figcaption>
</figure>




```
from paintmixer import *
KS_dict = load_KS_dict(dict_path='paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics_KS_dict.pkl')
filter_KS_dict(KS_dict=KS_dict, target_hex_list=None, illuminant="D65", K_inst=1, max_length=len(KS_dict))
filter_KS_dict_alpha(KS_dict=KS_dict, illuminant="D65", K_inst=1, max_length=4)
```
<figure id="code:filter_KSDICT_ALPHA">
  <figcaption class="arithmatex">
    <strong>Listing B.10:</strong> Execution parameters and entry-point function to evaluate the scale repeatability error
  </figcaption>
</figure>


```
from paintmixer import *
KS_dict = load_KS_dict(dict_path='paintmixer/paintmixer_data/Winsor_and_Newton_Professional_Acrylics_KS_dict.pkl')
subfolder_directory = "./paintmixer/paintmixer_data/val2017" # COCO dataset
coverage = calc_effective_coverage(KS_dict, subfolder_directory, n_targets = 100, DE00_tolerance = 0.01, K_inst=1)
_, top10_array = extract_global_median_cut_palette(subfolder_directory, num_colors=10)
```
<figure id="code:calc_effective_coverage">
  <figcaption class="arithmatex">
    <strong>Listing B.11:</strong> Execution parameters and entry-point function to evaluate the scale repeatability error
  </figcaption>
</figure>


```
from paintmixer import *
xyzval = df_results["final_XYZ"].to_numpy() # these results are returned by the formulation for the mixed samples
dataset_comparison_toHEX_verification(meas_path="paintmixer/paintmixer_data/acrylic_eval_compare_patches_coco_CB.csv", hex_list=xyzval, illuminant="D50")
```
<figure id="code:calc_meastohex_coco2017valCB">
  <figcaption class="arithmatex">
    <strong>Listing B.12:</strong> Execution parameters and entry-point function to evaluate the scale repeatability error
  </figcaption>
</figure>



```
from paintmixer import *
system_comparison()
```
<figure id="code:systems_comparison">
  <figcaption class="arithmatex">
    <strong>Listing B.13:</strong> Execution parameters and entry-point function to evaluate the scale repeatability error
  </figcaption>
</figure>

## <a id="bibliography"></a>References

<a id="ref-Pavlidis2021"></a>
<span class="csl-left-margin">[\[1\] ](#citeback-Pavlidis2021-1 "Jump back to text")</span><span class="csl-right-inline">G. Pavlidis, *[A brief history of colour theory](https://doi.org/10.1007/978-3-030-87771-2)*. Springer, 2021. </span>

<a id="ref-Oleari2015"></a>
<span class="csl-left-margin">[\[2\] ](#citeback-Oleari2015-1 "Jump back to text")</span><span class="csl-right-inline">C. Oleari, *Standard colorimetry: Definitions, algorithms and software*. John Wiley & Sons, Inc., 2016. </span>

<a id="ref-Wandwell1995"></a>
<span class="csl-left-margin">[\[3\] ](#citeback-Wandwell1995-1 "Jump back to text")</span><span class="csl-right-inline">B. Wandell, *Foundations of vision*. 1995 \[Online\]. Available: <https://wandell.github.io/FOV-1995/chapter-3-the-photoreceptor-mosaic>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-Billmeyer2019"></a>
<span class="csl-left-margin">[\[4\] ](#citeback-Billmeyer2019-1 "Jump back to text")</span><span class="csl-right-inline">R. S. Burns, *Billmeyer and saltzmann’s principles of color technology*, 4th ed. Wiley, 2019. </span>

<a id="ref-Schanda2007"></a>
<span class="csl-left-margin">[\[5\] ](#citeback-Schanda2007-1 "Jump back to text")</span><span class="csl-right-inline">J. Schanda, *Colorimetry: Understanding the CIE system*. John Wiley & Sons, Inc., 2007. </span>

<a id="ref-cie2019_d65"></a>
<span class="csl-left-margin">[\[6\] ](#citeback-cie2019_d65-1 "Jump back to text")</span><span class="csl-right-inline">International Commission on Illumination (CIE), “[CIE standard illuminant D65](https://doi.org/10.25039/CIE.DS.hjfjmt59).” Vienna, AT, 2019. </span>

<a id="ref-cie2022_d50"></a>
<span class="csl-left-margin">[\[7\] ](#citeback-cie2022_d50-1 "Jump back to text")</span><span class="csl-right-inline">International Commission on Illumination (CIE), “[CIE standard illuminant D50](https://doi.org/10.25039/CIE.DS.etgmuqt5).” Vienna, AT, 2022. </span>

<a id="ref-cie2019_cmf1931"></a>
<span class="csl-left-margin">[\[8\] ](#citeback-cie2019_cmf1931-1 "Jump back to text")</span><span class="csl-right-inline">International Commission on Illumination (CIE), “[Colour-matching functions of CIE 1931 standard colorimetric observer](https://doi.org/10.25039/CIE.DS.xvudnb9b).” Vienna, AT, 2019. </span>

<a id="ref-STOCKMAN201987"></a>
<span class="csl-left-margin">[\[9\] ](#citeback-STOCKMAN201987-1 "Jump back to text")</span><span class="csl-right-inline">A. Stockman, “<span class="nocase">Cone fundamentals and CIE standards</span>,” *Current Opinion in Behavioral Sciences*, vol. 30, pp. 87–93, 2019, doi: [10.1016/j.cobeha.2019.06.005](https://doi.org/10.1016/j.cobeha.2019.06.005). </span>

<a id="ref-Lindbloom2017_2"></a>
<span class="csl-left-margin">[\[10\] ](#citeback-Lindbloom2017_2-1 "Jump back to text")</span><span class="csl-right-inline">B. J. Lindbloom, “<span class="nocase">RGB to XYZ</span>,” Apr. 08, 2017. \[Online\]. Available: <http://www.brucelindbloom.com/index.html?Eqn_RGB_to_XYZ.html>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-Lindbloom2017"></a>
<span class="csl-left-margin">[\[11\] ](#citeback-Lindbloom2017-1 "Jump back to text")</span><span class="csl-right-inline">B. J. Lindbloom, “RGB/XYZ Matrices,” Apr. 07, 2017. \[Online\]. Available: <http://www.brucelindbloom.com/index.html?Eqn_RGB_XYZ_Matrix.html>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-Lindbloom2017_XYZ_to_RGB"></a>
<span class="csl-left-margin">[\[12\] ](#citeback-Lindbloom2017_XYZ_to_RGB-1 "Jump back to text")</span><span class="csl-right-inline">B. J. Lindbloom, “<span class="nocase">XYZ to RGB</span>,” Apr. 08, 2017. \[Online\]. Available: <http://www.brucelindbloom.com/index.html?Eqn_XYZ_to_RGB.html>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-Chromatic_Adaptation"></a>
<span class="csl-left-margin">[\[13\] ](#citeback-Chromatic_Adaptation-1 "Jump back to text")</span><span class="csl-right-inline">B. J. Lindbloom, “Chromatic Adaptation,” 2017. \[Online\]. Available: <http://www.brucelindbloom.com/index.html?Eqn_ChromAdapt.html>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-Lindbloom2007_XYZ_to_Lab"></a>
<span class="csl-left-margin">[\[14\] ](#citeback-Lindbloom2007_XYZ_to_Lab-1 "Jump back to text")</span><span class="csl-right-inline">B. J. Lindbloom, “<span class="nocase">XYZ to Lab</span>,” 2017. \[Online\]. Available: <http://www.brucelindbloom.com/index.html?Eqn_XYZ_to_Lab.html>. \[Accessed: Aug. 04, 2026\]</span>

<a id="ref-Lindbloom2007_XYZ_to_Lab_cont"></a>
<span class="csl-left-margin">[\[15\] ](#citeback-Lindbloom2007_XYZ_to_Lab_cont-1 "Jump back to text")</span><span class="csl-right-inline">B. J. Lindbloom, “<span class="nocase">A Continuity Study of the CIE L\* Function</span>,” 2017. \[Online\]. Available: <http://www.brucelindbloom.com/index.html?LContinuity.html>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-Lindbloom2017b"></a>
<span class="csl-left-margin">[\[16\] ](#citeback-Lindbloom2017b-1 "Jump back to text")</span><span class="csl-right-inline">B. J. Lindbloom, “Lab to XYZ,” 2017. \[Online\]. Available: <http://www.brucelindbloom.com/index.html?Eqn_Lab_to_XYZ.html>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-wyszecki_stiles_1982"></a>
<span class="csl-left-margin">[\[17\] ](#citeback-wyszecki_stiles_1982-1 "Jump back to text")</span><span class="csl-right-inline">G. Wyszecki and W. S. Stiles, *Color science: Concepts and methods, quantitative data and formulae*, 2nd ed. Wiley-Interscience, 1982. </span>

<a id="ref-CVRL_cie2012xyzcc2"></a>
<span class="csl-left-margin">[\[18\] ](#citeback-CVRL_cie2012xyzcc2-1 "Jump back to text")</span><span class="csl-right-inline">Color and Vision Research Labs (CVRL), “<span class="nocase">CIE (2012) 2-deg ‘physiologically-relevant’ xyz chromaticity coordinates</span>,” 2025. \[Online\]. Available: <http://www.cvrl.org/database/text/cienewxyz/cie2012xyzcc2.htm>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-CVRL_ciexyzpr"></a>
<span class="csl-left-margin">[\[19\] ](#citeback-CVRL_ciexyzpr-1 "Jump back to text")</span><span class="csl-right-inline">Color and Vision Research Labs (CVRL), “<span class="nocase">New CIE XYZ functions transformed from the CIE (2006) LMS functions</span>.” 2026 \[Online\]. Available: <http://www.cvrl.org/ciexyzpr.htm>. \[Accessed: Aug. 04, 2026\]</span>

<a id="ref-Lindbloom2017_de00"></a>
<span class="csl-left-margin">[\[20\] ](#citeback-Lindbloom2017_de00-1 "Jump back to text")</span><span class="csl-right-inline">B. J. Lindbloom, “Delta E (CIE 2000),” Apr. 08, 2017. \[Online\]. Available: <http://www.brucelindbloom.com/index.html?Eqn_DeltaE_CIE2000.html>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-10.1002_col.20070"></a>
<span class="csl-left-margin">[\[21\] ](#citeback-10.1002_col.20070-1 "Jump back to text")</span><span class="csl-right-inline">G. Sharma, W. Wu, and E. N. Dalal, “<span class="nocase">The CIEDE2000 color-difference formula: Implementation notes, supplementary test data, and mathematical observations</span>,” *Color Research & Application*, vol. 30, no. 1, pp. 21–30, 2005, doi: <https://doi.org/10.1002/col.20070>. \[Online\]. Available: <https://onlinelibrary.wiley.com/doi/abs/10.1002/col.20070>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-techkonusa"></a>
<span class="csl-left-margin">[\[22\] ](#citeback-techkonusa-1 "Jump back to text")</span><span class="csl-right-inline">C. Stanza and J. Qian, “<span class="nocase">Delta E: Demystifying the CIE ΔE 2000 Formula</span>,” 2025. \[Online\]. Available: <https://techkonusa.com/demystifying-the-cie-delta-e-2000-formula/>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-Haase1992"></a>
<span class="csl-left-margin">[\[23\] ](#citeback-Haase1992-1 "Jump back to text")</span><span class="csl-right-inline">C. S. Haase and G. W. Meyer, “Modeling pigmented materials for realistic image synthesis,” in *ACM transactions on graphics*, 1992, vol. 11, pp. 303–335. </span>

<a id="ref-jax2018github"></a>
<span class="csl-left-margin">[\[24\] ](#citeback-jax2018github-1 "Jump back to text")</span><span class="csl-right-inline">J. Bradbury *et al.*, “JAX: Composable transformations of Python+NumPy programs.” 2018 \[Online\]. Available: <http://github.com/jax-ml/jax></span>

<a id="ref-Nocedal2006"></a>
<span class="csl-left-margin">[\[25\] ](#citeback-Nocedal2006-1 "Jump back to text")</span><span class="csl-right-inline">J. Nocedal and S. J. Wright, *Numerical optimization*, 2. ed. New York \[u.a.\]: Springer, 2006. </span>

<a id="ref-Oikonomou2025"></a>
<span class="csl-left-margin">[\[26\] ](#citeback-Oikonomou2025-1 "Jump back to text")</span><span class="csl-right-inline">D. Oikonomou and N. Loizou, “[Safeguarded stochastic polyak step sizes for non-smooth optimization: Robust performance without small (sub)gradients](https://doi.org/10.48550/ARXIV.2512.02342).” arXiv, 2025. </span>

<a id="ref-Sapunov2024"></a>
<span class="csl-left-margin">[\[27\] ](#citeback-Sapunov2024-1 "Jump back to text")</span><span class="csl-right-inline">G. Sapunov, *Deep learning with JAX*. Shelter Island: Manning, 2024. </span>

<a id="ref-Yu2010"></a>
<span class="csl-left-margin">[\[28\] ](#citeback-Yu2010-1 "Jump back to text")</span><span class="csl-right-inline">X. Yu and M. Gen, *[Introduction to evolutionary algorithms](https://doi.org/10.1007/978-1-84996-129-5)*. Springer, 2010. </span>

<a id="ref-pagmoPSO2024"></a>
<span class="csl-left-margin">[\[29\] ](#citeback-pagmoPSO2024-1 "Jump back to text")</span><span class="csl-right-inline"><span class="nocase">pagmo development team</span>, “Particle swarm optimization (PSO),” 2024. \[Online\]. Available: <https://esa.github.io/pagmo2/docs/cpp/algorithms/pso.html></span>

<a id="ref-Pedersen2010TuningS"></a>
<span class="csl-left-margin">[\[30\] ](#citeback-Pedersen2010TuningS-1 "Jump back to text")</span><span class="csl-right-inline">M. E. H. Pedersen, “Tuning & simplifying heuristical optimization,” 2010 \[Online\]. Available: <https://api.semanticscholar.org/CorpusID:107805461></span>

<a id="ref-Ozaki2020"></a>
<span class="csl-left-margin">[\[31\] ](#citeback-Ozaki2020-1 "Jump back to text")</span><span class="csl-right-inline">Y. Ozaki, Y. Tanigaki, S. Watanabe, and M. Onishi, “Multiobjective tree-structured parzen estimator for computationally expensive optimization problems,” in *Proceedings of the 2020 genetic and evolutionary computation conference*, June 2020, pp. 533–541, doi: [10.1145/3377930.3389817](https://doi.org/10.1145/3377930.3389817). </span>

<a id="ref-optuna_2019"></a>
<span class="csl-left-margin">[\[32\] ](#citeback-optuna_2019-1 "Jump back to text")</span><span class="csl-right-inline">T. Akiba, S. Sano, T. Yanase, T. Ohta, and M. Koyama, “Optuna: A next-generation hyperparameter optimization framework,” in *Proceedings of the 25th ACM SIGKDD international conference on knowledge discovery and data mining*, 2019, pp. 2623–2631, doi: [10.1145/3292500.3330701](https://doi.org/10.1145/3292500.3330701) \[Online\]. Available: <https://doi.org/10.1145/3292500.3330701></span>

<a id="ref-Heckbert1982"></a>
<span class="csl-left-margin">[\[33\] ](#citeback-Heckbert1982-1 "Jump back to text")</span><span class="csl-right-inline">P. Heckbert, “Color image quantization for frame buffer display,” *SIGGRAPH Comput. Graph.*, vol. 16, no. 3, pp. 297–307, July 1982, doi: [10.1145/965145.801294](https://doi.org/10.1145/965145.801294). </span>

<a id="ref-Matousek2002"></a>
<span class="csl-left-margin">[\[34\] ](#citeback-Matousek2002-1 "Jump back to text")</span><span class="csl-right-inline">J. Matoušek, *Lectures on discrete geometry*. New York: Springer, 2002. </span>

<a id="ref-Virtanen2020"></a>
<span class="csl-left-margin">[\[35\] ](#citeback-Virtanen2020-1 "Jump back to text")</span><span class="csl-right-inline">P. Virtanen *et al.*, “SciPy 1.0: Fundamental algorithms for scientific computing in python,” *Nature Methods*, vol. 17, no. 3, pp. 261–272, Feb. 2020, doi: [10.1038/s41592-019-0686-2](https://doi.org/10.1038/s41592-019-0686-2). \[Online\]. Available: <https://docs.scipy.org/doc/scipy/reference/>. \[Accessed: Aug. 04, 2026\]</span>

<a id="ref-10.1145/235815.235821"></a>
<span class="csl-left-margin">[\[36\] ](#citeback-10.1145/235815.235821-1 "Jump back to text")</span><span class="csl-right-inline">C. B. Barber, D. P. Dobkin, and H. Huhdanpaa, “The quickhull algorithm for convex hulls,” *ACM Trans. Math. Softw.*, vol. 22, no. 4, pp. 469–483, Dec. 1996, doi: [10.1145/235815.235821](https://doi.org/10.1145/235815.235821). \[Online\]. Available: <https://doi.org/10.1145/235815.235821></span>

<a id="ref-Edelsbrunner2014"></a>
<span class="csl-left-margin">[\[37\] ](#citeback-Edelsbrunner2014-1 "Jump back to text")</span><span class="csl-right-inline">H. Edelsbrunner, *A short course in computational geometry and topology*, 1st ed. Cham: Springer International Publishing AG, 2014. </span>

<a id="ref-Barber2020"></a>
<span class="csl-left-margin">[\[38\] ](#citeback-Barber2020-1 "Jump back to text")</span><span class="csl-right-inline">C. B. Barber, “Qdelaunay – delaunay triangulation,” 2020. \[Online\]. Available: <http://www.qhull.org/html/qdelaun.htm></span>

<a id="ref-Bellock2019"></a>
<span class="csl-left-margin">[\[39\] ](#citeback-Bellock2019-1 "Jump back to text")</span><span class="csl-right-inline">K. E. Bellock, “Source code for alphashape.alphashape,” 2019. \[Online\]. Available: <https://alphashape.readthedocs.io/en/stable/_modules/alphashape/alphashape.html>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-Bellock2019a"></a>
<span class="csl-left-margin">[\[40\] ](#citeback-Bellock2019a-1 "Jump back to text")</span><span class="csl-right-inline">K. E. Bellock, “Source code for alphashape.optimizealpha,” 2019. \[Online\]. Available: <https://alphashape.readthedocs.io/en/stable/_modules/alphashape/optimizealpha.html#optimizealpha>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-JCGMGUM"></a>
<span class="csl-left-margin">[\[41\] ](#citeback-JCGMGUM-1 "Jump back to text")</span><span class="csl-right-inline">BIPM *et al.*, *[Evaluation of measurement data — Guide to the expression of uncertainty in measurement](https://doi.org/10.59161/JCGM100-2008E)*. Joint Committee for Guides in Metrology, JCGM 100:2008. </span>

<a id="ref-JCGM101"></a>
<span class="csl-left-margin">[\[42\] ](#citeback-JCGM101-1 "Jump back to text")</span><span class="csl-right-inline">BIPM *et al.*, *[Evaluation of measurement data — Supplement 1 to the “Guide to the expression of uncertainty in measurement” — Propagation of distributions using a Monte Carlo method](https://doi.org/10.59161/JCGM101-2008)*. Joint Committee for Guides in Metrology, JCGM 101:2008. </span>

<a id="ref-Bevington2002"></a>
<span class="csl-left-margin">[\[43\] ](#citeback-Bevington2002-1 "Jump back to text")</span><span class="csl-right-inline">P. R. Bevington, *Data reduction and error analysis for the physical sciences*. McGraw, 2002, p. 320. </span>

<a id="ref-ASTMe308"></a>
<span class="csl-left-margin">[\[44\] ](#citeback-ASTMe308-1 "Jump back to text")</span><span class="csl-right-inline">ASTM International, “<span class="nocase">Standard Practice for Computing the Colors of Objects by Using the CIE System</span>,” 2018, doi: [10.1520/E0308-18](https://doi.org/10.1520/E0308-18). </span>

<a id="ref-GG2025"></a>
<span class="csl-left-margin">[\[45\] ](#citeback-GG2025-1 "Jump back to text")</span><span class="csl-right-inline">G&G GmbH, *Betriebsanleitung: Tischwaagen - modell PLC*. 2025. </span>

<a id="ref-variableinc2025"></a>
<span class="csl-left-margin">[\[46\] ](#citeback-variableinc2025-1 "Jump back to text")</span><span class="csl-right-inline">Variable, Inc., “Spectro 1 Pro: Technical Specifications,” 2025. \[Online\]. Available: <https://variableinc.com/product/spectro-1-pro-affordable-precision-spectrophotometer/>. \[Accessed: Sept. 08, 2025\]</span>

<a id="ref-Townsend2011"></a>
<span class="csl-left-margin">[\[47\] ](#citeback-Townsend2011-1 "Jump back to text")</span><span class="csl-right-inline">J. Townsend, “The yellowing/bleaching behaviour of oil paint- further investigations into significant colour change as a response to dark storage followed by light exposure,” in *ICOM committee for conservation 16th triennial meeting lisbon portugal 19-23 september 2011*, Critério Artes Gráficas, Lda.; ICOM Committee for Conservation, 2011. </span>

<a id="ref-Lindbloom2017a"></a>
<span class="csl-left-margin">[\[48\] ](#citeback-Lindbloom2017a-1 "Jump back to text")</span><span class="csl-right-inline">B. J. Lindbloom, “RGB working space information,” 2017. \[Online\]. Available: <http://brucelindbloom.com/index.html?WorkingSpaceInfo.html#ColorSets>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-Lin2014"></a>
<span class="csl-left-margin">[\[49\] ](#citeback-Lin2014-1 "Jump back to text")</span><span class="csl-right-inline">T.-Y. Lin *et al.*, “[<span class="nocase">Microsoft COCO: Common Objects in Context</span>](https://doi.org/10.1007/978-3-319-10602-1_48),” in *Computer vision – ECCV 2014*, Springer International Publishing, 2014, pp. 740–755. </span>

<a id="ref-coco2017val"></a>
<span class="csl-left-margin">[\[50\] ](#citeback-coco2017val-1 "Jump back to text")</span><span class="csl-right-inline">T.-Y. Lin *et al.*, “MS COCO 2017 validation image dataset.” COCO Consortium, 2017 \[Online\]. Available: <http://images.cocodataset.org/zips/val2017.zip>. \[Accessed: July 24, 2026\]</span>

<a id="ref-Cormen2022"></a>
<span class="csl-left-margin">[\[51\] ](#citeback-Cormen2022-1 "Jump back to text")</span><span class="csl-right-inline">T. H. Cormen, *Introduction to algorithms*, Fourth edition. Cambridge, Massachusetts: The MIT Press, 2022. </span>

<a id="ref-Biscani2020"></a>
<span class="csl-left-margin">[\[52\] ](#citeback-Biscani2020-1 "Jump back to text")</span><span class="csl-right-inline">F. Biscani and D. Izzo, “A parallel global multiobjective framework for optimization: pagmo,” *Journal of Open Source Software*, vol. 5, no. 53, p. 2338, 2020, doi: [10.21105/joss.02338](https://doi.org/10.21105/joss.02338). \[Online\]. Available: <https://doi.org/10.21105/joss.02338></span>

<a id="ref-pagmoSADE2024"></a>
<span class="csl-left-margin">[\[53\] ](#citeback-pagmoSADE2024-1 "Jump back to text")</span><span class="csl-right-inline"><span class="nocase">pagmo development team</span>, “Self-adaptive differential evolution (jDE and iDE),” 2024. \[Online\]. Available: <https://esa.github.io/pagmo2/docs/cpp/algorithms/sade.html></span>

<a id="ref-Berns2003"></a>
<span class="csl-left-margin">[\[54\] ](#citeback-Berns2003-1 "Jump back to text")</span><span class="csl-right-inline">R. S. Berns and E. R. de la Rie, “The effect of the refractive index of a varnish on the appearance of oil paintings,” *Studies in Conservation*, vol. 48, no. 4, pp. 251–262, 2003 \[Online\]. Available: <http://www.jstor.org/stable/1506914>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-GIMP2025"></a>
<span class="csl-left-margin">[\[55\] ](#citeback-GIMP2025-1 "Jump back to text")</span><span class="csl-right-inline">A. D. Moss, S. Kimball, and P. Mattis, “Gimpimage-convert-indexed.c,” 2025. \[Online\]. Available: <https://gitlab.gnome.org/GNOME/gimp/-/blob/master/app/core/gimpimage-convert-indexed.c>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-Miller2002"></a>
<span class="csl-left-margin">[\[56\] ](#citeback-Miller2002-1 "Jump back to text")</span><span class="csl-right-inline">V. Miller, “Recommended guide for determining and reporting uncertainties for balances and scales,” 2002. \[Online\]. Available: <https://www.nist.gov/system/files/documents/2017/04/28/NISTIR6919.pdf>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-CMT"></a>
<span class="csl-left-margin">[\[57\] ](#citeback-CMT-1 "Jump back to text")</span><span class="csl-right-inline">Z. M. Kovács-Vajna, “Color Mixing Tools,” 2023. \[Online\]. Available: <https://zsolt-kovacs.unibs.it/colormixingtools>. \[Accessed: Aug. 24, 2026\]</span>

<a id="ref-sensuallogic"></a>
<span class="csl-left-margin">[\[58\] ](#citeback-sensuallogic-1 "Jump back to text")</span><span class="csl-right-inline">C. Skeel, T. Scheel, and A. Lehmann, “Sensuallogic,” 2025. \[Online\]. Available: <https://sensuallogic.com>. \[Accessed: Aug. 23, 2026\]</span>

<a id="ref-TryColorsDevelopers2026"></a>
<span class="csl-left-margin">[\[59\] ](#citeback-TryColorsDevelopers2026-1 "Jump back to text")</span><span class="csl-right-inline">TryColors Developers, “How trycolors works,” Aug. 23, 2026. \[Online\]. Available: <https://trycolors.com/how-it-works></span>

<a id="ref-Pexels2019"></a>
<span class="csl-left-margin">[\[60\] ](#citeback-Pexels2019-1 "Jump back to text")</span><span class="csl-right-inline">光曦 刘 [liuguangxi]. “Photo by 光曦 刘 from Pexels,” Accessed: Aug. 24, 2026. \[Online\]. Available: <https://www.pexels.com/photo/lavender-field-near-green-hills-in-countryside-4242690/></span>

<a id="ref-wn_wn_oil"></a>
<span class="csl-left-margin">[\[61\] ](#citeback-wn_wn_oil-1 "Jump back to text")</span><span class="csl-right-inline">Winsor & Newton EU. “Artists’ Oil,” Accessed: Aug. 24, 2026. [Online]. Available: <https://eu.winsornewton.com/collections/artists-oil.>

<a id="ref-wn_acrylic"></a>
<span class="csl-left-margin">[\[62\] ](#citeback-wn_acrylic-1 "Jump back to text")</span><span class="csl-right-inline">Winsor & Newton EU. “Professional Acrylic,” Accessed: Aug. 24, 2026. [Online]. Available: <https://eu.winsornewton.com/collections/professional-acrylic>

[^1]: The perceived color may differ from the object’s color through other properties like shape and size, environmental factors like surrounding colors, or observer’s idiosyncrasies.

[^2]: A more complete model of the human vision system would have to include color constancy, compression and opponency phenomena, in addition to cone cell distribution or the observer’s age dependant transmittance characteristic for the lens and macula. Color constancy is the ability to recognize a color across different lighting conditions, compression means that sensibility to changes in lightness is increased for darker colors, and opponency means that the tristimulus signals are transformed to three pairs of opposite colors before reaching the brain. This opponency explains many inconsistencies in color perception and interaction. For details see <a id="citeback-Billmeyer2019-1"></a>[\[4, Ch. 2\]](#ref-Billmeyer2019) This exhaustive model will not be required in this project.

[^3]: They are also called cone fundamentals, or color matching functions of the LMS color space.

[^4]: Color temperature is defined by the blackbody radiator in accordance with Planck’s law. Its spectrum is only determined by its temperature <a id="citeback-Oleari2015-4"></a>[\[2, p. 70\]](#ref-Oleari2015).

[^5]: A color model describes a method to represent a color as a tuple of numbers (RGB, CMYK).

[^6]: Color system here means both color model and color space.

[^7]: For details see <a id="citeback-Schanda2007-4"></a>[\[5, p. 264\]](#ref-Schanda2007).

[^8]: Printers use CMYK because cyan, magenta and yellow are the subtractive primary colors; ideally, each of them perfectly absorbs one of the additive primaries red, green and blue.

[^9]: The “Atlas of the Munsell color system” is a publication that maps the eponymous color ordering system along perceptually uniform scales to specify colors based on appearance. Such systems use either a subset of hue, saturation, lightness, chroma, colorfulness and brightness (Munsell, NCS, RAL, HSV), or primaries (RGB, CMYK, Pantone) as axes to classify a color’s appearance and relation to others <a id="citeback-Billmeyer2019-7"></a>[\[4, pp. 37–50\]](#ref-Billmeyer2019).

[^10]: Considering <a id="citeback-Lindbloom2007_XYZ_to_Lab_cont-1"></a>[\[15\]](#ref-Lindbloom2007_XYZ_to_Lab_cont), a different value for $(841/108)$ will be used for calculations. The conversion back to XYZ is covered in <a id="citeback-Lindbloom2017b-1"></a>[\[16\]](#ref-Lindbloom2017b).

[^11]: The asterisks in ($\ref{eq:cielab_deltaEab}$) disambiguate the terms from earlier usages, as in ANLAB <a id="citeback-Billmeyer2019-8"></a>[\[4, p. 75\]](#ref-Billmeyer2019).

[^12]: For details on its derivation see <a id="citeback-Schanda2007-7"></a>[\[5, pp. 91–97\]](#ref-Schanda2007) and <a id="citeback-Billmeyer2019-9"></a>[\[4, pp. 100–105\]](#ref-Billmeyer2019).

[^13]: As the CIEDE2000 formula only reports overall color difference, difference splitting is performed. For details see function `DE00_LCH()` and <a id="citeback-Billmeyer2019-13"></a>[\[4, p. 105\]](#ref-Billmeyer2019).

[^14]: For details on the calculation steps for ($\ref{eq:r_lambda_i}$) and ($\ref{eq:r_lambda_i_inf}$) see <a id="citeback-Haase1992-1"></a>[\[23\]](#ref-Haase1992).

[^15]: The masstone of a paint is the pure, optically opaque color out of the paint tube.

[^16]: This inertia weight PSO variant corresponds to `variant=1` of the `pygmo.pso` class we are using <a id="citeback-pagmoPSO2024-1"></a>[\[29\]](#ref-pagmoPSO2024).

[^17]: Multiobjective Tree-Structured Parzen Estimator (MOTPE) is introduced and empirically evaluated against its alternatives in <a id="citeback-Ozaki2020-1"></a>[\[31\]](#ref-Ozaki2020).

[^18]: The algorithm is defined in <a id="citeback-10.1145/235815.235821-1"></a>[\[36\]](#ref-10.1145/235815.235821).

[^19]: The triangulation is performed by lifting the points to $\mathbb{R}^4$ and calculating the convex hull. The fourth coordinate $\omega$ is calculated with $\omega = x^2 + y^2 + z^2$. Facets with a negative value in the lifting dimension, here $\omega$, have an outside-facing surface normal that is downward in that dimension, and are projected back to $\mathbb{R}^3$ as the Delaunay triangulation <a id="citeback-Barber2020-1"></a>[\[38\]](#ref-Barber2020).

[^20]: Specifically, we can provide the scale uncertainty in units of weight and through a model function convert it into the corresponding change in spectral reflectance of the mixture to determine the expected color difference for a given weighing process.

[^21]: Spectrophotometers may also be used to measure absolute spectral reflectance and transmittance, as well as the spectral transmittance factor.

[^22]: Lambertian reflectance is the property of a surface that reflects light uniformly in all directions.

[^23]: This sphere is characterized by having an inner Lambertian surface resulting in its lossless spectral reflectance property. At each surface point, the incident light comes from all directions.

[^24]: See tables 6.9 and 6.17 in <a id="citeback-ASTMe308-1"></a>[\[44\]](#ref-ASTMe308).

[^25]: Reproducibility refers to the consistency of repeatability given slight procedural changes. A metric for reproducibility between two instruments is the Hotelling’s T-squared test calculated for a specific confidence limit <a id="citeback-Billmeyer2019-21"></a>[\[4, pp. 127–128\]](#ref-Billmeyer2019).

[^26]: The technical specification is in Tab. <a href="#tab:scale_technical_data" data-reference-type="ref" data-reference="tab:scale_technical_data">B.1</a> <a id="citeback-GG2025-1"></a>[\[45\]](#ref-GG2025).

[^27]: The paints’ exact product name and their color index (CI) are listed in Tab. <a href="#tab:acrylics_technical_data" data-reference-type="ref" data-reference="tab:acrylics_technical_data">B.5</a>.

[^28]: This process was repeated for Winsor & Newton Artist’s Oils colors to verify that the implemented characterization works for various sets of colorants. The sample patches are listed in Section <a href="#sec:appendix_colorant_characterization" data-reference-type="ref" data-reference="sec:appendix_colorant_characterization">8.2</a>.

[^29]: The acrylic paint showed perceptible changes in color over multiple days, so being dry to the touch is an insufficient criterion.

[^30]: Further iterative methods of nonlinear optimization, available with <a id="citeback-Virtanen2020-2"></a>[\[35, V. 1.14.1\]](#ref-Virtanen2020), have been tested, including the Nelder-Mead method and Powell’s method, but prove inferior through higher inaccuracy and calculation time. For example, SLSQP was unable to resolve the differences between initial guesses and measurements for Cadmium Yellow Medium above $550\,\mathrm{nm}$. The Differential Evolution metaheuristic shows sufficient accuracy after parameter tuning, but remains substantially slower than L-BFGS-B for this optimization problem.

[^31]: Complete parameter configuration and top-level function call used to generate these results are provided in Listing <a href="#code:generate_KS_dict" data-reference-type="ref" data-reference="code:generate_KS_dict">B.2</a>.

[^32]: For reference, the elapsed wall time to perform this optimization, using a current mobile CPU available to us, takes around $63\,\mathrm{s}$. This time can be reduced to $37\,\mathrm{s}$ by selecting the default value for the `jac` parameter at the cost of optimization accuracy.

[^33]: Complete parameter configuration and top-level function call used to generate these following results are provided in Listing <a href="#code:gamut_setup" data-reference-type="ref" data-reference="code:gamut_setup">B.9</a>.

[^34]: The calculated sRGB gamut volume is similar to the $832870{\Delta E^*_{\text{ab}}}^3$ value reported for a D50 illuminant in <a id="citeback-Lindbloom2017a-1"></a>[\[48\]](#ref-Lindbloom2017a), which also mentions that the sRGB space only covers about $35\%$ of the space of colors that could be visible to the human eye, therein named the Lab gamut.

[^35]: Complete parameter configuration and top-level function call used to generate these results are provided in Listing <a href="#code:calc_effective_coverage" data-reference-type="ref" data-reference="code:calc_effective_coverage">B.11</a>.

[^36]: For further details on asymptotic notation we refer to <a id="citeback-Cormen2022-1"></a>[\[51, p. 56\]](#ref-Cormen2022).

[^37]: Complete parameter configuration and top-level function call used to generate these following results are provided in Listing <a href="#code:filter_KSDICT_ALPHA" data-reference-type="ref" data-reference="code:filter_KSDICT_ALPHA">B.10</a>.

[^38]: The softmax function also causes the required input parameter bounding, so the BFGS variant could also be used; considering only four input dimensions and our single loss output, without significant decrease in performance.

[^39]: We implemented another `pygmo` method, to be evoked by parameter `calc_method="SADE"`, but chose to not include it in the comparison because of its comparatively low performance. While the PSO implementation only has one round of parallel evaluations, the SADE implementation runs twice, whereby the results found in the first round are blocked for the second round to encourage the discovery of additional combinations. This is done by checking the current generation’s colorant combination, as the set of integer indexes that belong to that combination, and returning a discouragingly high loss value. As we are facing a multimodal problem, meaning it has multiple optimal solutions, this so called sequential niching approach can increase solution diversity <a id="citeback-Yu2010-3"></a>[\[28, pp. 165–170\]](#ref-Yu2010), <a id="citeback-pagmoSADE2024-1"></a>[\[53\]](#ref-pagmoSADE2024).

[^40]: Complete parameter configuration and top-level function call used to generate these results are provided in Listing <a href="#code:calc_effective_coverage" data-reference-type="ref" data-reference="code:calc_effective_coverage">B.11</a>.

[^41]: See Section <a href="#sec:theory_error_analysis" data-reference-type="ref" data-reference="sec:theory_error_analysis">2.4</a> for details.

[^42]: For more details on installation and usage see Section <a href="#sec:gimp_setup" data-reference-type="ref" data-reference="sec:gimp_setup">8.4</a>.

[^43]: See the function `find_split_candidate` and how it uses `R_SCALE, G_SCALE, B_SCALE` and biases `R_SCALE` for small palettes, and also consider function `compute_color_rgb`, in <a id="citeback-GIMP2025-2"></a>[\[55\]](#ref-GIMP2025).

[^44]: The outline can optionally be stored as vectorized image for printing.

[^45]: The implementation of the $\Delta E_{00}$ differs from the function used during color formulation, as it needs to be vectorized for efficient bulk processing.

[^46]: We assume the scale repeatability distribution to be normal, however a normality test is inconclusive as the repeatability error is smaller than the scale resolution; the frequency distribution is under-resolved.

[^47]: Complete parameter configuration and top-level function call used to generate these results are provided in Listings <a href="#code:repeatability_scale" data-reference-type="ref" data-reference="code:repeatability_scale">B.3</a> and <a href="#code:spectral_error_by_scale_error" data-reference-type="ref" data-reference="code:spectral_error_by_scale_error">B.4</a>.

[^48]: Complete parameter configuration and top-level function call used to generate these results are provided in Listing <a href="#code:plot_acrylic_analysis_chisq" data-reference-type="ref" data-reference="code:plot_acrylic_analysis_chisq">B.6</a>.

[^49]: Complete parameter configuration and top-level function call used to generate these results are provided in Listings <a href="#code:dataset_quality_verification" data-reference-type="ref" data-reference="code:dataset_quality_verification">B.5</a>.

[^50]: Complete parameter configuration and top-level function call used to generate these results are provided in Listing <a href="#code:plot_acrylic_analysis_chisq" data-reference-type="ref" data-reference="code:plot_acrylic_analysis_chisq">B.6</a>.

[^51]: Specifically, this refers to the recently released version 4.0. The commercial color formulation system *SensualLogic* claims to be based on *Color Mixing Tools*, a closed-source MATLAB library with restricted redistribution developed by Zsolt Miklós Kovács-Vajna working at the *University of Brescia’s Department of Information Engineering* <a id="citeback-CMT-1"></a>[\[57\]](#ref-CMT).

[^52]: Complete parameter configuration and top-level function call used to generate these results are provided in Listing <a href="#code:calc_results_unmix" data-reference-type="ref" data-reference="code:calc_results_unmix">B.7</a>.

[^53]: Complete parameter configuration and top-level function call used to generate these results are provided in Listing <a href="#code:systems_comparison" data-reference-type="ref" data-reference="code:systems_comparison">B.13</a>.

[^54]: We infer this by the reported values alone. It is not explicitly claimed or defined on the website.

[^55]: Complete parameter configuration and top-level function call used to generate these results are provided in Listing <a href="#code:calc_meastohex_coco2017valCB" data-reference-type="ref" data-reference="code:calc_meastohex_coco2017valCB">B.12</a>.
