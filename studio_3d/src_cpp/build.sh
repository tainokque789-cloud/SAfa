#!/bin/bash
# Compila o motor 3D (g++ -O3, C++17, pthread). Sem dependencias externas.
set -e
cd "$(dirname "$0")"
CXX="${CXX:-g++}"
echo "[build] usando $CXX ($($CXX --version | head -1))"
$CXX -O3 -ffast-math -march=native -std=c++17 -pthread -Wall -o engine engine.cpp 2>&1 | head -50
echo "[build] binario: $(ls -la engine)"
