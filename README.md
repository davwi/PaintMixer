# PaintMixer
[![Documentation](https://img.shields.io/badge/docs-github%20pages-blue.svg)](https://davwi.github.io/PaintMixer/) [![PyPI version](https://img.shields.io/pypi/v/paintmixer.svg)](https://pypi.org/project/paintmixer/)

PaintMixer implements a paint mixture formulation system for turbid media, i.e. artist's acrylic and oil paint, using the two-constant Saunderson-Kubela-Munk model.

## Installation as GIMP Plug-In (GNU/Linux)

You can use PaintMixer within `GIMP` to formulate the paint mixture recipes for a given image. 

+ Intallation with the `PYPI` version:

```bash
python3 -m pip install "paintmixer[gimp]" \
  --target="$HOME/.config/GIMP/3.0/plug-ins/outlined3/deps" \
  --break-system-packages \
&& cp "$HOME/.config/GIMP/3.0/plug-ins/outlined3/deps/paintmixer/paintmixer_data/outlined3/outlined3.py" \
      "$HOME/.config/GIMP/3.0/plug-ins/outlined3/"
```

+ Or alternatively from the repository root: `python3 -m pip install ".[gimp]" --target="$HOME/.config/GIMP/3.0/plug-ins/outlined3/deps" --break-system-packages && cp outlined3.py "$HOME/.config/GIMP/3.0/plug-ins/outlined3/"` 

The plug-in should show up in the `GUI` under the horizontal tab named `Plugins` at the top. The results will be printed in the error console; its best to add that tab to the sidebar. Tested with `GIMP 3.0.4`.

<p align="center">
  <img src="/paintmixer_docs/docs/assets/pandoc_tex_to_md/gui.jpg" width="60%" style="max-width: 400px;" alt="GUI">
</p>

The above outputs a recipe for each target color in the following format:

~~~
reference_name: reference_colors_1
target_sRGB: [0. 0. 0.]
primary DE00: 12.8957
calculated_sRGB: [45. 49. 53.]
Formulation in dezigram to cover: 1113cm^2
	Phthalo_Green_Blue  :	 59.5450
	Dioxazine_Purple    :	 74.9536
	Ivory_Black         :	 75.0000
~~~

## Installation and Usage for Development

### Documentation
The theoretical background, the implementation rationale, as well as an evaluation of this formulation system is available [here](https://davwi.github.io/PaintMixer/).

![Overview Image](/paintmixer_docs/docs/assets/pandoc_tex_to_md/PaintMixerPackage_main_diagram-Usage_new.png)

### Initialize the Virtual Environment (GNU/Linux)

With `python3 -m venv ~/.venvs/venv_paintmixerpackage`, there is one way to create a virtual environment. After activating it with `source ~/.venvs/venv_paintmixerpackage/bin/activate` you can use `pip` to install packages, as in `pip install <package name>`. You can use `pip list` to get a list of all installed packages in the environment. You can deactivate the `venv` with the command `deactivate`.

### <a id="sec:how-to-build-the-package-locally-for-testing-and-development"></a>How to Build the Package Locally for Testing and Development?

Within the activated `venv`, navigate to the package root folder (where `pyproject.toml` is located), and execute `pip install -e ".[full]"`. You can repeat this process when you want to update the package; the previously installed package versions will be overwritten. Now, you should be able to use the software as a package. You can execute the unit tests with `python paintmixer_tests/paintmixer_test.py` from the package root within the `venv`.

The unit test matches for a system using OpenBLAS on a Skylake-X processor architecture, determined by using `OPENBLAS_VERBOSE=2 python -c "import numpy; numpy.dot(numpy.zeros(2), numpy.zeros(2))"` in bash, and AVX-512 instruction set, which should appear in the return value of `import numpy; numpy.show_config()` within the python environment. Using different hardware can result in slightly different results and cause a unit test failure.

This project redistributes software from third parties; install the `pip-licenses` package and use `pip-licenses --format=plain-vertical --with-license-file --no-license-path --output-file=NOTICE` to generate the required notice.

### Usage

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

## Contributing

Contribution of more paint sets' spectral measurements in a compatible data format would be a very useful addition for users without spectrophotometers or high precision weighing scales. 

## License
For all executable code, we use the GNU Affero General Public License.
~~~
PaintMixer --- A color formulation system for artists' paints
Copyright (C) 2026 David Wittig

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU Affero General Public License as
published by the Free Software Foundation, either version 3 of the
License, or (at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU Affero General Public License for more details.

You should have received a copy of the GNU Affero General Public License
along with this program.  If not, see <http://www.gnu.org/licenses/>.
~~~

To the extent possible under law, measurement data in the `./paintmixer/paintmixer_data/**` subdirectory is dedicated to the public domain under [Attribution-NonCommercial-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-nc-sa/4.0/).

To the extent possible under law, documentation in the `./paintmixer_docs/**` subdirectory is under copyright protection by the respective author.

### Third-Party Licenses
This project redistributes software from third parties. For a full list of dependencies and their licenses see [NOTICE](./NOTICE).



