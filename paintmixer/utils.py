"""
AI Tool Usage Disclaimer: In part, AI-based tools were used to assist during the implementation of this codebase for occasional debugging and questions related to basic syntax and usage of native and third-party functions. AI was used to create boilerplate docstrings from the type hints. All code has been reviewed, and tested line-by-line by the author. The author considers this usage as minor, similar to using search engines and package documentation.

This module contains helper functions relating to colorimetric conversion and specification.
"""

import os # for data import/export
import numpy as np # for everything
from typing import Any, List, Tuple, Dict, Union # for type hints
import pickle

# global variables
# CVRL, “New CIE XYZ functions transformed from the CIE (2006) LMS functions.” 2026. Accessed: Aug. 04, 2026. [Online]. Available: http://www.cvrl.org/ciexyzpr.htm
xbar_1nm = [0.02214302, 0.02601285, 0.03043036, 0.03544325, 0.04109640, 0.04742986, 0.05447394, 0.06223612, 0.07070048, 0.07982513, 0.08953803, 0.09974848, 0.11040190, 0.12145660, 0.13287410, 0.14462140, 0.15664680, 0.16879010, 0.18083280, 0.19252160, 0.20357290, 0.21375310, 0.22313480, 0.23192450, 0.24038920, 0.24885230, 0.25758960, 0.26649910, 0.27535320, 0.28389210, 0.29182460, 0.29892000, 0.30529930, 0.31120310, 0.31690470, 0.32270870, 0.32881940, 0.33492420, 0.34054520, 0.34516880, 0.34825540, 0.34941530, 0.34890750, 0.34717460, 0.34467050, 0.34184830, 0.33902400, 0.33599260, 0.33242760, 0.32801570, 0.32246370, 0.31562250, 0.30782010, 0.29947710, 0.29097760, 0.28266460, 0.27479620, 0.26743120, 0.26058470, 0.25427490, 0.24852540, 0.24330390, 0.23834140, 0.23332530, 0.22796190, 0.22197810, 0.21517350, 0.20756190, 0.19921830, 0.19022900, 0.18069050, 0.17071540, 0.16044710, 0.15002440, 0.13957050, 0.12919200, 0.11898590, 0.10906150, 0.09951424, 0.09041850, 0.08182895, 0.07376817, 0.06619477, 0.05906380, 0.05234242, 0.04600865, 0.04006154, 0.03454373, 0.02949091, 0.02492140, 0.02083981, 0.01723591, 0.01407924, 0.01134516, 0.00901966, 0.00709773, 0.00557115, 0.00439457, 0.00351630, 0.00288764, 0.00246159, 0.00220635, 0.00214956, 0.00233709, 0.00281893, 0.00364918, 0.00489136, 0.00662936, 0.00894290, 0.01190224, 0.01556989, 0.01997668, 0.02504698, 0.03067530, 0.03674999, 0.04315171, 0.04978584, 0.05668554, 0.06391651, 0.07154352, 0.07962917, 0.08821473, 0.09726978, 0.10675040, 0.11661920, 0.12684680, 0.13740600, 0.14824710, 0.15930760, 0.17051810, 0.18180260, 0.19310900, 0.20450850, 0.21611660, 0.22806500, 0.24050150, 0.25354410, 0.26713000, 0.28113510, 0.29541640, 0.30981170, 0.32416780, 0.33843190, 0.35257860, 0.36658390, 0.38042440, 0.39409880, 0.40769720, 0.42134840, 0.43520030, 0.44942060, 0.46416160, 0.47943950, 0.49521800, 0.51143950, 0.52802330, 0.54486960, 0.56188980, 0.57901370, 0.59618820, 0.61337840, 0.63058970, 0.64792230, 0.66548660, 0.68337820, 0.70167740, 0.72041100, 0.73944950, 0.75862850, 0.77778850, 0.79677500, 0.81545300, 0.83373890, 0.85154930, 0.86878620, 0.88533760, 0.90115880, 0.91652780, 0.93182450, 0.94745240, 0.96383880, 0.98125960, 0.99929530, 1.01734300, 1.03479000, 1.05101100, 1.06552200, 1.07842100, 1.08994400, 1.10032000, 1.10976700, 1.11843800, 1.12626600, 1.13313800, 1.13895200, 1.14362000, 1.14709500, 1.14946400, 1.15083800, 1.15132600, 1.15103300, 1.15000200, 1.14806100, 1.14499800, 1.14062200, 1.13475700, 1.12729800, 1.11834200, 1.10803300, 1.09651500, 1.08392800, 1.07038700, 1.05593400, 1.04059200, 1.02438500, 1.00734400, 0.98952680, 0.97112130, 0.95232570, 0.93332480, 0.91428770, 0.89527980, 0.87601570, 0.85616070, 0.83542350, 0.81355650, 0.79045650, 0.76643640, 0.74187770, 0.71712190, 0.69247170, 0.66816000, 0.64426970, 0.62084500, 0.59792430, 0.57554100, 0.55372960, 0.53254120, 0.51202180, 0.49220700, 0.47312240, 0.45474170, 0.43687190, 0.41931210, 0.40189800, 0.38449860, 0.36705920, 0.34971670, 0.33263050, 0.31593410, 0.29973740, 0.28411890, 0.26910530, 0.25470770, 0.24093190, 0.22777920, 0.21524310, 0.20330100, 0.19192760, 0.18109870, 0.17079140, 0.16098420, 0.15165770, 0.14279360, 0.13437370, 0.12638080, 0.11879790, 0.11160880, 0.10479750, 0.09834835, 0.09224597, 0.08647506, 0.08101986, 0.07586514, 0.07099633, 0.06639960, 0.06206225, 0.05797409, 0.05412533, 0.05050600, 0.04710606, 0.04391411, 0.04091411, 0.03809067, 0.03543034, 0.03292138, 0.03055672, 0.02834146, 0.02628033, 0.02437465, 0.02262306, 0.02101935, 0.01954647, 0.01818727, 0.01692727, 0.01575417, 0.01465854, 0.01363571, 0.01268205, 0.01179394, 0.01096778]
ybar_1nm = [0.00245219, 0.00285222, 0.00329912, 0.00379747, 0.00435277, 0.00497172, 0.00566101, 0.00642162, 0.00725031, 0.00814017, 0.00907986, 0.01005608, 0.01106456, 0.01210522, 0.01318014, 0.01429377, 0.01545004, 0.01664093, 0.01785302, 0.01907018, 0.02027369, 0.02144805, 0.02260041, 0.02374789, 0.02491247, 0.02612106, 0.02739923, 0.02874993, 0.03016909, 0.03165145, 0.03319038, 0.03477912, 0.03641495, 0.03809569, 0.03981843, 0.04157940, 0.04337098, 0.04517180, 0.04695420, 0.04868718, 0.05033657, 0.05187611, 0.05332218, 0.05470603, 0.05606335, 0.05743393, 0.05885107, 0.06030809, 0.06178644, 0.06326570, 0.06472352, 0.06614749, 0.06757256, 0.06904928, 0.07063280, 0.07238339, 0.07435960, 0.07659383, 0.07911436, 0.08195345, 0.08514816, 0.08872657, 0.09266008, 0.09689723, 0.10137460, 0.10601450, 0.11073770, 0.11551110, 0.12031220, 0.12511610, 0.12989570, 0.13462990, 0.13933090, 0.14402350, 0.14873720, 0.15350660, 0.15836440, 0.16331990, 0.16837610, 0.17353650, 0.17880480, 0.18418190, 0.18965590, 0.19521010, 0.20082590, 0.20648280, 0.21218260, 0.21802790, 0.22415860, 0.23073020, 0.23791600, 0.24587060, 0.25460230, 0.26407600, 0.27424900, 0.28506800, 0.29648370, 0.30850100, 0.32113930, 0.33441750, 0.34835360, 0.36296010, 0.37822750, 0.39413590, 0.41065820, 0.42775950, 0.44539930, 0.46353960, 0.48213760, 0.50114300, 0.52049720, 0.54013870, 0.56002080, 0.58009720, 0.60031720, 0.62062560, 0.64093980, 0.66107720, 0.68081340, 0.69990440, 0.71808900, 0.73515930, 0.75118210, 0.76631430, 0.78073520, 0.79464480, 0.80820740, 0.82138170, 0.83407010, 0.84617110, 0.85757990, 0.86824080, 0.87830610, 0.88799070, 0.89752110, 0.90713470, 0.91699470, 0.92692950, 0.93667310, 0.94594820, 0.95446750, 0.96198340, 0.96843900, 0.97382890, 0.97815190, 0.98141060, 0.98366690, 0.98520810, 0.98638130, 0.98753570, 0.98902280, 0.99108110, 0.99349130, 0.99591720, 0.99802050, 0.99946080, 0.99999300, 0.99975570, 0.99898390, 0.99791230, 0.99677370, 0.99573560, 0.99471150, 0.99355340, 0.99211560, 0.99025490, 0.98785960, 0.98493240, 0.98150360, 0.97760350, 0.97326110, 0.96847640, 0.96313690, 0.95710620, 0.95025400, 0.94245690, 0.93368970, 0.92428930, 0.91467070, 0.90523330, 0.89636130, 0.88830690, 0.88084620, 0.87364450, 0.86637550, 0.85872030, 0.85042950, 0.84150470, 0.83201090, 0.82201540, 0.81158680, 0.80078740, 0.78965150, 0.77820530, 0.76647330, 0.75447850, 0.74224730, 0.72982290, 0.71725250, 0.70458180, 0.69185530, 0.67910090, 0.66628460, 0.65335950, 0.64028070, 0.62700660, 0.61351480, 0.59984940, 0.58606820, 0.57222610, 0.55837460, 0.54455350, 0.53076730, 0.51701300, 0.50328890, 0.48959500, 0.47594420, 0.46239580, 0.44901540, 0.43586220, 0.42298970, 0.41041520, 0.39803560, 0.38573000, 0.37339070, 0.36092450, 0.34828600, 0.33557020, 0.32289630, 0.31037040, 0.29808650, 0.28611600, 0.27448220, 0.26319530, 0.25226280, 0.24169020, 0.23148090, 0.22163780, 0.21216220, 0.20305420, 0.19431240, 0.18592270, 0.17782740, 0.16996540, 0.16228410, 0.15473970, 0.14730810, 0.14001690, 0.13290130, 0.12599130, 0.11931200, 0.11288200, 0.10671130, 0.10080520, 0.09516653, 0.08979594, 0.08469044, 0.07984009, 0.07523372, 0.07086061, 0.06671045, 0.06277360, 0.05904179, 0.05550703, 0.05216139, 0.04899699, 0.04600578, 0.04317885, 0.04050755, 0.03798376, 0.03559982, 0.03334856, 0.03122332, 0.02921780, 0.02732601, 0.02554223, 0.02386121, 0.02227859, 0.02079020, 0.01939185, 0.01807939, 0.01684817, 0.01569188, 0.01460446, 0.01358062, 0.01261573, 0.01170696, 0.01085608, 0.01006476, 0.00933338, 0.00866128, 0.00804605, 0.00748113, 0.00695999, 0.00647707, 0.00602768, 0.00560817, 0.00521669, 0.00485179, 0.00451201, 0.00419594]
zbar_1nm = [0.10960900, 0.12900770, 0.15120470, 0.17644410, 0.20495170, 0.23692460, 0.27251230, 0.31178200, 0.35470640, 0.40114730, 0.45083690, 0.50341640, 0.55863610, 0.61627340, 0.67609820, 0.73788220, 0.80130190, 0.86555730, 0.92957910, 0.99212930, 1.05182100, 1.10750900, 1.15952700, 1.20886900, 1.25683400, 1.30500800, 1.35475800, 1.40559400, 1.45641400, 1.50596000, 1.55282600, 1.59590200, 1.63576800, 1.67357300, 1.71060400, 1.74828000, 1.78750400, 1.82660900, 1.86310800, 1.89433200, 1.91747900, 1.93052900, 1.93481900, 1.93265000, 1.92639500, 1.91843700, 1.91043000, 1.90122400, 1.88900000, 1.87199600, 1.84854500, 1.81779200, 1.78162700, 1.74251400, 1.70274900, 1.66443900, 1.62920700, 1.59736000, 1.56889600, 1.54382300, 1.52215700, 1.50361100, 1.48667300, 1.46959500, 1.45070900, 1.42844000, 1.40158700, 1.37009400, 1.33422000, 1.29427500, 1.25061000, 1.20369600, 1.15431600, 1.10328400, 1.05134700, 0.99917890, 0.94739580, 0.89662220, 0.84739810, 0.80015760, 0.75523790, 0.71278790, 0.67251980, 0.63409760, 0.59724330, 0.56173130, 0.52749210, 0.49488090, 0.46425860, 0.43588410, 0.40993130, 0.38642610, 0.36505660, 0.34548120, 0.32740950, 0.31059390, 0.29481020, 0.27981940, 0.26541000, 0.25140840, 0.23767530, 0.22412110, 0.21074840, 0.19758390, 0.18465740, 0.17200180, 0.15969180, 0.14794150, 0.13694280, 0.12682790, 0.11767960, 0.10949700, 0.10209430, 0.09527993, 0.08890075, 0.08283548, 0.07700982, 0.07144001, 0.06615436, 0.06117199, 0.05650407, 0.05215121, 0.04809566, 0.04431720, 0.04079734, 0.03751912, 0.03446846, 0.03163764, 0.02901901, 0.02660364, 0.02438164, 0.02234097, 0.02046415, 0.01873456, 0.01713788, 0.01566174, 0.01429644, 0.01303702, 0.01187897, 0.01081725, 0.00984647, 0.00896069, 0.00815281, 0.00741603, 0.00674412, 0.00613142, 0.00557278, 0.00506346, 0.00459917, 0.00417597, 0.00379029, 0.00343895, 0.00311934, 0.00282904, 0.00256572, 0.00232719, 0.00211128, 0.00191577, 0.00173859, 0.00157792, 0.00143213, 0.00129978, 0.00117967, 0.00107069, 0.00097186, 0.00088225, 0.00080102, 0.00072739, 0.00066063, 0.00060011, 0.00054524, 0.00049548, 0.00045036, 0.00040945, 0.00037233, 0.00033867, 0.00030814, 0.00028044, 0.00025530, 0.00023249, 0.00021178, 0.00019298, 0.00017590, 0.00016039, 0.00014631, 0.00013350, 0.00012187, 0.00011129, 0.00010166, 0.00009291, 0.00008494, 0.00007769, 0.00007109, 0.00006508, 0.00005960, 0.00005461, 0.00005005, 0.00004590, 0.00004211, 0.00003865, 0.00003550, 0.00003261, 0.00002998, 0.00002757, 0.00002536, 0.00002335, 0.00002150, 0.00001981, 0.00001827, 0.00001685, 0.00001555, 0.00001435, 0.00001326, 0.00001225, 0.00001133, 0.00001048, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000]

def KS_to_SD(K_lambda: List[float], S_lambda: List[float], K1: float, K2: float, K_inst: float) -> np.ndarray:
	"""
	Converts K and S values to spectral distribution using the Saunderson correction.

	Args:
		K_lambda (List[float]): Absorption coefficient at each wavelength.
		S_lambda (List[float]): Scattering coefficient at each wavelength.
		K1 (float): Internal reflection correction.
		K2 (float): Surface reflection correction.
		K_inst (float): Define if you want model SPIN = 1, SPEX = 0, or inbetween

	Returns:
		np.ndarray: Reflectance spectrum.

	References:
		- R. S. Burns, Billmeyer and Saltzmann’s Principles of Color Technology, 4th. Wiley, 2019, isbn: 978-1-119-36722-2.
	"""
	Ks = K_lambda
	Ss = S_lambda
	K1 = K1
	K2 = K2
	K_inst = K_inst
	Ri_inf = np.empty((len(Ks), 0))
	Rm = np.empty((len(Ks), 0))

	# from contextlib import redirect_stderr, redirect_stdout
	#with open(os.devnull, "w") as f, redirect_stdout(f), redirect_stderr(f):
	for i in range(len(Ks)):
		eps = 1e-10
		Ri_inf = np.append(Ri_inf, 1 + (Ks[i]/(Ss[i]+eps)) - ((Ks[i]/(Ss[i]+eps))**2 + 2*(Ks[i]/(Ss[i]+eps)))**(1/2)) # internal reflectance
		Rm = np.append(Rm, K_inst * K1 + (((1-K1)*(1-K2)*Ri_inf[i])/(np.clip(1-(K2*Ri_inf[i]), min=eps)))) # Saunderson Correction

	return Rm #Rm == SD

def SD_to_XYZ(sd: List[float], illuminant: str = None) -> Tuple[float, float, float]:
	"""
	Converts a given spectral distribution [0,1] to CIE XYZ color coordinates [0,1].
	Includes bandpass error correction using ASTM E308-18 values.

	Args:
		sd (List[float]): A list of spectral values from 400 to 700nm in 10nm steps.
		illuminant (str): The scene illuminant.

	Returns:
		Tuple[float, float, float]: The corresponding X, Y, Z tristimulus values.

	Raises:
		ValueError: If the spectral distribution length is not equal to 31.

	References:
		- https://cie.co.at/data-tables
		- CIE 2022, CIE standard illuminant D50, International Commission on Illumination (CIE), Vienna, AT, DOI: 10.25039/CIE.DS.etgmuqt5
		- CIE 2019, CIE standard illuminant D65, International Commission on Illumination (CIE), Vienna, AT, DOI: 10.25039/CIE.DS.hjfjmt59
		- CIE 2019, Colour-matching functions of CIE 1931 standard colorimetric observer, International Commission on Illumination (CIE), Vienna, AT, DOI: 10.25039/CIE.DS.xvudnb9b
		- ASTM International, “Standard Practice for Computing the Colors of Objects by Using the CIE System,” 2018. doi: 10.1520/E0308-18.

	"""
	if len(sd) != 31:
		raise ValueError("Spectral distribution must contain 31 values (from 400 to 700nm in 10nm steps).")

	# CIE 1931 2 Degree Standard Observer CMF; (adapted to match spectrum from 400 to 700nm in 10nm steps)
	xbar = [0.01431000, 0.04351000, 0.13438000, 0.28390000, 0.34828000, 0.33620000, 0.29080000, 0.19536000, 0.09564000, 0.03201000, 0.00490000, 0.00930000, 0.06327000, 0.16550000, 0.29040000, 0.43344990, 0.59450000, 0.76210000, 0.91630000, 1.02630000, 1.06220000, 1.00260000, 0.85444990, 0.64240000, 0.44790000, 0.28350000, 0.16490000, 0.08740000, 0.04677000, 0.02270000, 0.01135916]
	ybar = [0.00039600, 0.00121000, 0.00400000, 0.01160000, 0.02300000, 0.03800000, 0.06000000, 0.09098000, 0.13902000, 0.20802000, 0.32300000, 0.50300000, 0.71000000, 0.86200000, 0.95400000, 0.99495010, 0.99500000, 0.95200000, 0.87000000, 0.75700000, 0.63100000, 0.50300000, 0.38100000, 0.26500000, 0.17500000, 0.10700000, 0.06100000, 0.03200000, 0.01700000, 0.00821000, 0.00410200]
	zbar = [0.06785001, 0.20740000, 0.64560000, 1.38560000, 1.74706000, 1.77211000, 1.66920000, 1.28764000, 0.81295010, 0.46518000, 0.27200000, 0.15820000, 0.07824999, 0.04216000, 0.02030000, 0.00875000, 0.00390000, 0.00210000, 0.00165000, 0.00110000, 0.00080000, 0.00034000, 0.00019000, 0.00005000, 0.00002000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000, 0.00000000]

	# Standard Illuminants
	D65 = [0.827549, 0.914860, 0.934318, 0.866823, 1.048650, 1.170080, 1.178120, 1.148610, 1.159230, 1.088110, 1.093540, 1.078020, 1.047900, 1.076890, 1.044050, 1.040460, 1.000000, 0.963342, 0.957880, 0.886856, 0.900062, 0.895991, 0.876987, 0.832886, 0.836992, 0.800268, 0.802146, 0.822778, 0.782842, 0.697213, 0.716091]
	D50 = [0.493081, 0.565128, 0.600338, 0.578175, 0.748249, 0.872472, 0.906122, 0.913681, 0.951085, 0.919627, 0.957237, 0.966133, 0.9729, 1.02099, 1.00755, 1.02317, 1.00, 0.97735, 0.98918, 0.934988, 0.976878, 0.992691, 0.990415, 0.957218, 0.988572, 0.956672, 0.98898, 1.03003, 0.99133, 0.873809, 0.916035]

	# ASTM E308-18 Table 6.17: D65, 1931, 10nm
	E308_18_T617_Wx = [0.097, 0.311, 1.164, 2.400, 3.506, 3.755, 3.298, 2.141, 1.001, 0.293, 0.028, 0.054, 0.581, 1.668, 2.860, 4.257, 5.632, 6.960, 8.344, 8.676, 9.120, 8.568, 7.119, 5.049, 3.522, 2.112, 1.229, 0.658, 0.331, 0.142, 0.074]
	E308_18_T617_Wy = [0.003, 0.009, 0.033, 0.092, 0.221, 0.413, 0.662, 0.973, 1.509, 2.107, 3.288, 5.122, 7.082, 8.833, 9.472, 9.830, 9.446, 8.709, 7.901, 6.357, 5.379, 4.259, 3.149, 2.070, 1.370, 0.794, 0.454, 0.240, 0.120, 0.051, 0.027]
	E308_18_T617_Wz = [0.460, 1.477, 5.581, 11.684, 17.532, 19.729, 18.921, 14.161, 8.730, 4.623, 2.769, 1.584, 0.736, 0.421, 0.191, 0.081, 0.034, 0.018, 0.015, 0.009, 0.007, 0.003, 0.001, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000]

	# ASTM E308-18 Table 6.9: D50, 1931, 10nm
	E308_18_T69_Wx = [0.058, 0.191, 0.751, 1.592, 2.519, 2.824, 2.556, 1.717, 0.832, 0.250, 0.025, 0.047, 0.538, 1.590, 2.770, 4.210, 5.662, 7.092, 8.681, 9.175, 9.966, 9.556, 8.099, 5.835, 4.199, 2.539, 1.517, 0.831, 0.423, 0.178, 0.096]
	E308_18_T69_Wy = [0.002, 0.005, 0.021, 0.060, 0.158, 0.310, 0.511, 0.776, 1.246, 1.783, 2.892, 4.610, 6.586, 8.435, 9.185, 9.733, 9.503, 8.882, 8.225, 6.728, 5.884, 4.752, 3.584, 2.392, 1.633, 0.954, 0.560, 0.304, 0.153, 0.064, 0.035]
	E308_18_T69_Wz = [0.277, 0.906, 3.603, 7.747, 12.593, 14.834, 14.659, 11.344, 7.240, 3.934, 2.447, 1.432, 0.688, 0.403, 0.186, 0.080, 0.035, 0.019, 0.016, 0.010, 0.008, 0.003, 0.002, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000]

	"""
	# calculation conventional
	X = Y = Z = N = 0

	if illuminant == "D65":         
		# convert spectrum to XYZ
		for i in range(len(sd)):
			N = N + (ybar[i] * D65[i] * 10) # 10 is the step size in nm for the measurements
			X = X + (xbar[i] * sd[i] * D65[i] * 10)
			Y = Y + (ybar[i] * sd[i] * D65[i] * 10)
			Z = Z + (zbar[i] * sd[i] * D65[i] * 10)
	else:
		for i in range(len(sd)):
			N = N + (ybar[i] * D50[i] * 10) # 10 is the step size in nm for the measurements
			X = X + (xbar[i] * sd[i] * D50[i] * 10)
			Y = Y + (ybar[i] * sd[i] * D50[i] * 10)
			Z = Z + (zbar[i] * sd[i] * D50[i] * 10)

	# return (X, Y, Z)
	return (1/N * X), (1/N * Y), (1/N * Z)
	"""

	# calculation with ASTM E308
	X = Y = Z = 0

	if illuminant == "D65":         
		# convert spectrum to XYZ
		for i in range(len(sd)):
			X = X + (E308_18_T617_Wx[i] * sd[i])
			Y = Y + (E308_18_T617_Wy[i] * sd[i])
			Z = Z + (E308_18_T617_Wz[i] * sd[i])
	else:
		for i in range(len(sd)):
			X = X + (E308_18_T69_Wx[i] * sd[i])
			Y = Y + (E308_18_T69_Wy[i] * sd[i])
			Z = Z + (E308_18_T69_Wz[i] * sd[i])

	return X/100, Y/100, Z/100

def XYZ_to_sRGB(XYZ_in: List[float], XYZ_illuminant: str=None) -> np.ndarray:
	"""
	Converts XYZ color space values [0,1] to sRGB color space [0,255].
	The XYZ illuminant should always be D65

	Args:
		XYZ_in (List[float]): Input XYZ color space values.
		XYZ_illuminant (str): Illuminant for XYZ values.

	Returns:
		np.ndarray: Corresponding sRGB values in the range 0-255.

	References:
		- B. J. Lindbloom. “RGB/XYZ Matrices,” [Online]. Available: http://www.brucelindbloom.com/index.html?Eqn_RGB_XYZ_Matrix.html.

	Examples:
		>>> XYZ = [0.167043, 0.180351, 0.274068]
		>>> XYZ_to_sRGB(XYZ, "D65")
		array([100.00057456, 119.999917  , 139.99987861])
	"""
	# make sure the input is in D65
	XYZ_in = ChromAdapt_XYZ(XYZ_in, XYZ_illuminant, "D65")		
	XYZ = np.array([XYZ_in])

	# linear transform from XYZ to sRGB for D65
	lintran_D65 = [[3.2404542, -1.5371385, -0.4985314], 
					[-0.9692660, 1.8760108, 0.0415560], 
					[0.0556434, -0.2040259, 1.0572252]]
	
	# linearize by matrix multiplication
	result = np.dot(lintran_D65, XYZ.transpose())

	# gamma correction of sRGB values
	for i in range(len(result)):
		if result[i] < 0.0031308:
			result[i] = 12.92 * result[i]
		else:
			result[i] = 1.055 * result[i]**(1/2.4) - 0.055

	return np.concatenate([255 * r for r in result])

def sRGB_to_XYZ(sRGB: List[float]) -> np.ndarray:
	"""
	Converts sRGB values [0,255] to XYZ [0,1] color space.

	Args:
		sRGB (List[float]): sRGB values to be converted.

	References:
		- B. J. Lindbloom, “RGB to XYZ.” [Online]. Available: http://www.brucelindbloom.com/index.html?Eqn_RGB_to_XYZ.html

	Returns:
		np.ndarray: Corresponding XYZ values.
	
	Examples:
		>>> sRGB = [100.00057456, 119.999917  , 139.99987861]
		>>> sRGB_to_XYZ(sRGB)
		array([0.16704301, 0.18035101, 0.274068  ])
	"""
	sRGB = np.array(sRGB) / 255.0
	
	# inverse gamma correction for sRGB
	def sRGB_companding_inverse(c):
		return ((c / 12.92) if (c <= 0.04045) else ((c + 0.055) / 1.055) ** 2.4)
	
	rgb = np.array([sRGB_companding_inverse(c) for c in sRGB])
	
	# sRGB to XYZ transformation matrix (sRGB with D65 illuminant)
	M = np.array([[0.4124564, 0.3575761, 0.1804375],
				[0.2126729, 0.7151522, 0.0721750],
				[0.0193339, 0.1191920, 0.9503041]])
	
	XYZ = np.dot(M, rgb)
		
	return XYZ

def XYZ_to_xyY(XYZ: List[float]) -> np.ndarray:
	"""
	Converts XYZ color space values [0,1] to xyY color space.

	Args:
		XYZ (List[float]): XYZ values to be converted.

	Returns:
		np.ndarray: Corresponding xyY values.
	
	Examples:
		>>> XYZ = [0.167043, 0.180351, 0.274068]
		>>> XYZ_to_xyY(XYZ)
		array([0.26879037, 0.29020439, 0.180351  ])
	"""
	X, Y, Z = np.array(XYZ)
	total = X + Y + Z
	if total == 0:
		return 0, 0, Y
	x = X / total
	y = Y / total
	return np.array([x, y, Y])

def xyY_to_XYZ(xyY: List[float]) -> np.ndarray:
	"""
	Converts xyY color space values to XYZ color space [0,1].

	Args:
		xyY (List[float]): xyY values to be converted.

	Returns:
		np.ndarray: Corresponding XYZ values.

	Examples:
		>>> xyY = [0.26879037, 0.29020439, 0.180351  ]
		>>> xyY_to_XYZ(xyY)
		array([0.26879037, 0.180351  , 0.274068  ])
	"""
	x, y, Y = np.array(xyY)
	X = (x * Y)/Y
	Y = Y
	Z = ((1-x-y)*Y)/(y)
	return np.array([X, Y, Z])

def HEX_to_sRGB(HEX: str) -> List[int]:
	"""
	Converts a hexadecimal color string to an RGB array [0,255].

	Args:
		hex (str): Hexadecimal color string.

	Returns:
		Tuple[int, int, int]: Corresponding RGB tuple.

	Raises:
		ValueError: If the hex string is not valid.

	Examples:
		>>> HEX = "#99AABB"
		>>> HEX_to_sRGB(HEX)
		(153, 170, 187)
	"""
	sRGB = tuple(int(HEX.lstrip('#')[i:i+2], 16) for i in (0, 2, 4))
	return sRGB

def sRGB_to_HEX(sRGB: List[float]) -> str:
	"""
	Converts sRGB [0,255] to a hexadecimal color string.

	Args:
		sRGB (List[float]): sRGB list.

	Returns:
		str: Corresponding hexadecimal color string.

	Examples:
		>>> sRGB = (153, 170, 187)
		>>> sRGB_to_HEX(sRGB)
		'#99aabb'
	"""
	sRGB = [np.round(max(0.0, min(255.0, v))) for v in sRGB] # clamp 
	sRGB = [int(val) for val in sRGB] # convert to int
	return '#{:02x}{:02x}{:02x}'.format(*sRGB)

def XYZ_to_Lab(XYZ: List[float], illuminant: str = None) -> np.ndarray:
	"""
	Convert an XYZ color value [0,1] to a Lab color value.

	Args:
		XYZ (List[float]): The XYZ color value.

	Raises:
		ValueError: If the an illuminant is not known.

	Returns:
		np.ndarray: The corresponding Lab color value.
	
	References:
		- B. J. Lindbloom, “A Continuity Study of the CIE L* Function.” [Online]. Available: http://www.brucelindbloom.com/index.html?Eqn_XYZ_to_Lab.html
		- B. J. Lindbloom, “Chromatic Adaptation.” [Online]. Available: http://www.brucelindbloom.com/index.html?Eqn_ChromAdapt.html
		- B. J. Lindbloom, “XYZ to Lab.” [Online]. Available: http://www.brucelindbloom.com/index.html?Eqn_XYZ_to_Lab.html

	"""
	# Reference whites
	ref_white_D65 = [95.047, 100.000, 108.883]
	ref_white_D50 = [96.422, 100.000, 82.521]
	
	XYZ = np.array(XYZ) * 100 # range conversion

	# Normalize by reference white
	if illuminant == "D65":
		XYZ = np.array([XYZ[i] / ref_white_D65[i] for i in range(3)])
	elif illuminant == "D50":
		XYZ = np.array([XYZ[i] / ref_white_D50[i] for i in range(3)])
	else:
		raise ValueError("Unknown illuminant input.")

	def f(t):
		# 0.008856 -> 216/24389 and 903.3 -> 24389/27 after http://www.brucelindbloom.com/Eqn_XYZ_to_Lab.html
		return (t ** (1/3) if t > (216/24389) else (((24389/27) * t + 16) / 116)) 
	
	f_XYZ = np.array([f(t) for t in XYZ])
	
	# Calculate L*, a*, and b*
	L = 116 * f_XYZ[1] - 16
	a = 500 * (f_XYZ[0] - f_XYZ[1])
	b = 200 * (f_XYZ[1] - f_XYZ[2])
	
	return np.array([L, a, b])

def ChromAdapt_XYZ(XYZ_input: List[float], illuminant_in: str = None, illuminant_out: str = None) -> List[float]:
	"""
	Chromatic adaptation in the XYZ domain using Bradford CAT.

	Args:
		XYZ_input (List[float]): Input XYZ color space values.
		illuminant_in (str): Illuminant for XYZ_input values.
		illuminant_out (str): Illuminant for output XYZ values.

	Returns:
		List[float]: XYZ values after CAT.

	Raises:
		ValueError: If the an illuminant or a combination is not known.

	References:
		- B. J. Lindbloom, “Chromatic Adaptation.” [Online]. Available: http://www.brucelindbloom.com/index.html?Eqn_ChromAdapt.html

	Examples:
		>>> XYZ = [0.167043, 0.180351, 0.274068]
		>>> ChromAdapt_XYZ(XYZ, "D50", "D65")
		array([0.17277834, 0.18317595, 0.36284592])
	"""
	if (illuminant_in == "D50") and (illuminant_out == "D65"):
		M_Bradford_D50_to_D65 = [[0.9555766, -0.0230393, 0.0631636],
								[-0.0282895,  1.0099416, 0.0210077],
								[0.0122982, -0.0204830, 1.3299098]]
		XYZ_D65 = np.dot(M_Bradford_D50_to_D65, np.array(XYZ_input).transpose())
		return XYZ_D65
	elif (illuminant_in == "D65") and (illuminant_out == "D50"):
		M_Bradford_D65_to_D50 = [[1.0478112,  0.0228866, -0.0501270],
								[0.0295424,  0.9904844, -0.0170491],
								[-0.0092345,  0.0150436,  0.7521316]]
		XYZ_D50 = np.dot(M_Bradford_D65_to_D50, np.array(XYZ_input).transpose())
		return XYZ_D50
	elif illuminant_in == illuminant_out:
		return XYZ_input
	else:
		raise ValueError("Unknown illuminant input:", str(illuminant_in))

def DE00_LCH(lab1: Tuple[float, float, float], lab2: Tuple[float, float, float]) -> Tuple[float, float, float]:
	"""
	Calculate the CIEDE2000 color difference with difference splitting between two Lab color values.

	Args:
		lab1 (Tuple[float, float, float]): The first Lab color value (L*, a*, b*).
		lab2 (Tuple[float, float, float]): The second Lab color value (L*, a*, b*).

	Returns:
		List[float]: The CIEDE2000 color difference as L,C,H color difference components.
	
	References:
		- R. S. Burns, Billmeyer and Saltzmann’s Principles of Color Technology, 4th. Wiley, 2019, isbn: 978-1-119-36722-2.

	Examples:
		>>> 
	"""
	L1, a1, b1 = lab1
	L2, a2, b2 = lab2
	
	avg_L = (L1 + L2) / 2

	C1 = np.sqrt(a1 ** 2 + b1 ** 2)
	C2 = np.sqrt(a2 ** 2 + b2 ** 2)
	
	avg_C = (C1 + C2) / 2
	
	G = 0.5 * (1 - np.sqrt((avg_C ** 7) / (avg_C ** 7 + 25 ** 7)))
	
	a1_prime = (1 + G) * a1
	a2_prime = (1 + G) * a2
	
	C1_prime = np.sqrt(a1_prime ** 2 + b1 ** 2)
	C2_prime = np.sqrt(a2_prime ** 2 + b2 ** 2)
	avg_C_prime = (C1_prime + C2_prime) / 2
	
	h1_prime = np.degrees(np.atan2(b1, a1_prime))
	if h1_prime < 0:
		h1_prime += 360
	
	h2_prime = np.degrees(np.atan2(b2, a2_prime))
	if h2_prime < 0:
		h2_prime += 360
	
	if abs(h1_prime - h2_prime) > 180:
		avg_H_prime = (h1_prime + h2_prime + 360) / 2
	else:
		avg_H_prime = (h1_prime + h2_prime) / 2
	
	T = 1 - 0.17 * np.cos(np.radians(avg_H_prime - 30)) \
		  + 0.24 * np.cos(np.radians(2 * avg_H_prime)) \
		  + 0.32 * np.cos(np.radians(3 * avg_H_prime + 6)) \
		  - 0.20 * np.cos(np.radians(4 * avg_H_prime - 63))
	
	if abs(h2_prime - h1_prime) <= 180:
		delta_h_prime = h2_prime - h1_prime
	elif abs(h2_prime - h1_prime) <= 180 and h2_prime <= h1_prime: 
		delta_h_prime = h2_prime - h1_prime + 360
	else:
		delta_h_prime = h2_prime - h1_prime - 360

	delta_L_prime = L2 - L1
	delta_C_prime = C2_prime - C1_prime

	delta_H_prime = 2 * np.sqrt(C1_prime * C2_prime) * np.sin(np.radians(delta_h_prime / 2)) # why rad?

	# Weighting functions
	S_L = 1 + ((0.015 * (avg_L - 50) ** 2) / np.sqrt(20 + (avg_L - 50) ** 2))
	S_C = 1 + 0.045 * avg_C_prime
	S_H = 1 + 0.015 * avg_C_prime * T
	
	# Delta theta and rotational factor
	delta_theta = 30 * np.exp(-((avg_H_prime - 275) / 25) ** 2)
	R_C = 2 * np.sqrt((avg_C_prime ** 7) / (avg_C_prime ** 7 + 25 ** 7))
	R_T = -R_C * np.sin(2 * np.radians(delta_theta))
	
	K_L = 1
	K_C = 1
	K_H = 1

	delta_E_00 = np.sqrt(
		(delta_L_prime / (K_L * S_L)) ** 2 +
		(delta_C_prime / (K_C * S_C)) ** 2 +
		(delta_H_prime / (K_H * S_H)) ** 2 +
		R_T * (delta_C_prime / (K_C * S_C)) * (delta_H_prime / (K_H * S_H))
	)
	
	# now difference splitting see billmeyer p.105
	phi = 0.5 * np.atan(R_T * (((K_C*S_C)*(K_H*S_H))/((K_H*S_H)**2 - (K_C*S_C)**2)))
	
	delta_L_prime_prime = delta_L_prime
	delta_C_prime_prime = delta_C_prime * np.cos(phi) + delta_H_prime * np.sin(phi)
	delta_H_prime_prime = delta_H_prime * np.cos(phi) - delta_C_prime * np.sin(phi)

	S_L_prime_prime = K_L*S_L
	S_C_prime_prime = (K_C*S_C) * np.sqrt((2*(K_H*S_H))/(2*(K_H*S_H) + R_T*(K_C*S_C)*np.tan(phi)))
	S_H_prime_prime = (K_H*S_H) * np.sqrt((2*(K_C*S_C))/(2*(K_C*S_C) + R_T*(K_H*S_H)*np.tan(phi)))

	delta_L_00 = delta_L_prime_prime/S_L_prime_prime
	delta_C_00 = delta_C_prime_prime/S_C_prime_prime
	delta_H_00 = delta_H_prime_prime/S_H_prime_prime

	return [delta_L_00,delta_C_00,delta_H_00]

def delta_e_2000(lab1: Tuple[float, float, float], lab2: Tuple[float, float, float]) -> float:
	"""
	Calculate the CIEDE2000 color difference between two Lab color values.

	Args:
		lab1 (Tuple[float, float, float]): The first Lab color value (L*, a*, b*).
		lab2 (Tuple[float, float, float]): The second Lab color value (L*, a*, b*).

	Returns:
		float: The CIEDE2000 color difference.

	Examples:
		>>> delta_e_2000([25.35309321,  12.06346259, -19.37587068], [ 28.14739378,   6.24332631, -16.49165281])
		np.float64(5.234976178617248)

	References:
		- B. J. Lindbloom. “Delta E (CIE 2000),” [Online]. Available: http://www.brucelindbloom.com/index.html?Eqn_DeltaE_CIE2000.html.
	"""
	L1, a1, b1 = lab1
	L2, a2, b2 = lab2
	
	# Compute \bar L' 
	avg_L = (L1 + L2) / 2

	# Compute C1 and C2
	C1 = np.sqrt(a1 ** 2 + b1 ** 2)
	C2 = np.sqrt(a2 ** 2 + b2 ** 2)
	
	# Average C
	avg_C = (C1 + C2) / 2
	
	# Compute G factor
	G = 0.5 * (1 - np.sqrt((avg_C ** 7) / (avg_C ** 7 + 25 ** 7)))
	
	# Adjusted a1' and a2'
	a1_prime = (1 + G) * a1
	a2_prime = (1 + G) * a2
	
	# Compute C1' and C2' and \bar C'
	C1_prime = np.sqrt(a1_prime ** 2 + b1 ** 2)
	C2_prime = np.sqrt(a2_prime ** 2 + b2 ** 2)
	avg_C_prime = (C1_prime + C2_prime) / 2
	
	# Compute h1' and h2'; see the reference's implementation notes for this section.
	h1_prime = np.degrees(np.atan2(b1, a1_prime))
	if h1_prime < 0:
		h1_prime += 360
	
	h2_prime = np.degrees(np.atan2(b2, a2_prime))
	if h2_prime < 0:
		h2_prime += 360
	
	# Average H'
	if abs(h1_prime - h2_prime) > 180:
		avg_H_prime = (h1_prime + h2_prime + 360) / 2
	else:
		avg_H_prime = (h1_prime + h2_prime) / 2
	
	# Compute T factor
	T = 1 - 0.17 * np.cos(np.radians(avg_H_prime - 30)) \
		  + 0.24 * np.cos(np.radians(2 * avg_H_prime)) \
		  + 0.32 * np.cos(np.radians(3 * avg_H_prime + 6)) \
		  - 0.20 * np.cos(np.radians(4 * avg_H_prime - 63))
	
	# Compute Dh'
	if abs(h2_prime - h1_prime) <= 180:
		delta_h_prime = h2_prime - h1_prime
	elif abs(h2_prime - h1_prime) <= 180 and h2_prime <= h1_prime: 
		delta_h_prime = h2_prime - h1_prime + 360
	else:
		delta_h_prime = h2_prime - h1_prime - 360

	# Compute DL', DC', and DH'
	delta_L_prime = L2 - L1
	delta_C_prime = C2_prime - C1_prime

	delta_H_prime = 2 * np.sqrt(C1_prime * C2_prime) * np.sin(np.radians(delta_h_prime / 2)) # why rad?

	# Weighting functions
	S_L = 1 + ((0.015 * (avg_L - 50) ** 2) / np.sqrt(20 + (avg_L - 50) ** 2))
	S_C = 1 + 0.045 * avg_C_prime
	S_H = 1 + 0.015 * avg_C_prime * T
	
	# Delta theta and rotational factor
	delta_theta = 30 * np.exp(-((avg_H_prime - 275) / 25) ** 2)
	R_C = 2 * np.sqrt((avg_C_prime ** 7) / (avg_C_prime ** 7 + 25 ** 7))
	R_T = -R_C * np.sin(2 * np.radians(delta_theta))
	
	# Constants for the DE_2000 calculation
	K_L = 1
	K_C = 1
	K_H = 1

	# Final DE_00 formula
	delta_E_00 = np.sqrt(
		(delta_L_prime / (K_L * S_L)) ** 2 +
		(delta_C_prime / (K_C * S_C)) ** 2 +
		(delta_H_prime / (K_H * S_H)) ** 2 +
		R_T * (delta_C_prime / (K_C * S_C)) * (delta_H_prime / (K_H * S_H))
	)
	
	return delta_E_00

def delta_e_2000_sRGB(sRGB_1: Tuple[int, int, int], sRGB_2: Tuple[int, int, int], illuminant: str = None) -> float:
	"""
	Calculate the CIEDE2000 color difference between two RGB color values.

	Args:
		sRGB_1 (Tuple[int, int, int]): The first RGB color value.
		sRGB_2 (Tuple[int, int, int]): The second RGB color value.

	Returns:
		float: The CIEDE2000 color difference.

	Raises:
		ValueError: If the input tuples are not of length 3.

	Examples:
		>>> delta_e_2000_sRGB([62.93484255, 55.15545944, 89.44854143], [62.16424378, 64.43465039, 91.67934619], illuminant="D65")
		np.float64(5.234976175824136)
	"""
	XYZ_1 = ChromAdapt_XYZ(sRGB_to_XYZ(sRGB_1), "D65", illuminant)	
	XYZ_2 = ChromAdapt_XYZ(sRGB_to_XYZ(sRGB_2), "D65", illuminant)

	Lab_1 = XYZ_to_Lab(XYZ_1, illuminant)
	Lab_2 = XYZ_to_Lab(XYZ_2, illuminant)
	
	return delta_e_2000(Lab_1, Lab_2)

def delta_e_1994(Lab1: Tuple[float, float, float], Lab2: Tuple[float, float, float]) -> float:
	"""
	Calculates the CIEDE1994 color difference between two Lab colors.

	Args:
		Lab1 (float): Lab value of the first color.
		Lab2 (float): Lab value of the second color.

	Returns:
		float: Delta E value (color difference).
	"""
	L1, a1, b1 = Lab1
	L2, a2, b2 = Lab2
	deltaL = L1 - L2
	deltaC = (np.sqrt(a1**2 + b1**2) - np.sqrt(a2**2 + b2**2))
	deltaH = np.sqrt((a1 - a2)**2 + (b1 - b2)**2 - deltaC**2)
	SL = 1
	SC = 1 + 0.045 * np.sqrt(a1**2 + b1**2)
	SH = 1 + 0.015 * np.sqrt(a1**2 + b1**2)
	
	deltaE94 = np.sqrt(((deltaL)/(1 * SL))**2 + ((deltaC)/(1 * SC))**2 + ((deltaH)/(1 * SH))**2)
	return deltaE94

def load_KS_dict(dict_path: str = None) -> Dict[str, Dict[str, np.ndarray]]:
	"""
	Load a stored colorant dataset.

	Args:
		dict_path (str): Location of stored file on disk. 

	Returns:
		Dict[str, Dict[str, np.ndarray]]: Dictionary of colorant specification.
	"""
	with open(dict_path, 'rb') as f:
		KS_dict = pickle.load(f)
	return KS_dict