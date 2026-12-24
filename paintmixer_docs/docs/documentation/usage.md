# Usage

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
