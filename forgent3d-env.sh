# Host toolchain for building Pyodide here (forgent3d): Python 3.14 from the conda env, its headers via pkg-config.
export PATH=/home/pyodide-host/bin:$PATH
export PKG_CONFIG_PATH=/home/pyodide-host/lib/pkgconfig:${PKG_CONFIG_PATH:-}
export PYODIDE_JOBS=12
# parallel ranged downloads for the build's wget calls (slow single connections here)
export PATH=/home/pyodide/forgent3d/bin:$PATH
# libffi's configure.ac needs libtool >= 2.5 (LT_SYS_SYMBOL_USCORE, ltdl.m4); the system has 2.4.6
export ACLOCAL_PATH=/home/pyodide-host/share/aclocal
