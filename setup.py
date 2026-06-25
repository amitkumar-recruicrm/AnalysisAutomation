from cx_Freeze import setup, Executable

build_exe_options = {
    "include_files": ["logo.png"],  # Include logo.png
    "packages": ["mysql.connector"],  # Include necessary packages
    # You can add more packages if needed
}

setup(
    name="DataAnalyser",
    version="1.1",
    description="It is for Data Analysis",
    options={"build_exe": build_exe_options},  # Add build options here
    executables=[Executable("script_opt.py", icon="logo.ico")],
)
