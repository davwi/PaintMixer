# Package Documentation

This project provides a color formulation system for artist’s paints by implementing the two-constant Saunderson–Kubelka–Munk model. Each package module and function is documented by its docstring.

## Project Layout

~~~ html
/package_root
├── /paintmixer
|   ├── /paintmixer_data
|   │   └── Winsor_and_Newton_Professional_Acrylics.csv
|   |
|   ├── __init__.py
|   ├── utils.py
|   ├── characterization.py
|   ├── filter.py
|   ├── unmix.py
│   └── misc.py
│
├── /paintmixer_docs <!--(1)!-->
|   ├── mkdocs.yml
│   └── /docs
│
├── /paintmixer_tests
|   ├── __init__.py
│   └── paintmixer_test.py
│
├── pyproject.toml
├── NOTICE
├── LICENSE
├── requirements.txt <!--(2)!-->
└── README.md
~~~

1.  Not included in the repository, because it is mostly for documentation.
2.  Not included in the repository, because it is mostly for documentation.

**AI Tool Usage Disclaimer:** In part, AI-based tools were used to assist during the implementation of this codebase for occasional debugging and questions related to basic syntax and usage of native and third-party functions. AI was used to create boilerplate docstrings from the type hints. All code has been reviewed, and tested line-by-line by the author. The author considers this usage as minor, similar to using package documentation.

