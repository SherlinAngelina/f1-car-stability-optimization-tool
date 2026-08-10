# CHARLOTTE - F1 Car Stability Optimization Tool Using Telemetry Data Analysis

CHARLOTTE is an AI-assisted motorsport engineering workstation designed for Formula 1 telemetry analysis and vehicle stability evaluation.

The system analyzes Formula 1 telemetry data to evaluate vehicle performance, identify instability patterns, compare drivers, and generate engineering-oriented recommendations.

## Project Overview

The project focuses on analyzing Formula 1 telemetry data to study vehicle stability and performance behavior.

CHARLOTTE uses telemetry parameters such as:

- Speed
- Throttle
- Braking
- Steering
- Lap and sector information

These parameters are processed to identify changes in vehicle behavior and stability.

The system provides:

- Telemetry analysis
- Vehicle stability scoring
- Instability detection
- Driver comparison
- Engineering recommendations
- Driver dashboards
- Race and session selection
- Motorsport-style visualization
- Digital twin and hologram visualization

## Objectives

The main objectives of CHARLOTTE are:

1. Analyze Formula 1 telemetry data.
2. Evaluate vehicle stability using telemetry-derived parameters.
3. Detect potential instability and oscillation patterns.
4. Compare driver performance.
5. Generate engineering recommendations based on the analysis.
6. Present the results through a professional motorsport engineering interface.

## Technology Stack

### Programming Language

Python

### Data and Analysis

- FastF1
- Pandas
- NumPy
- Scikit-learn

### Visualization

- Matplotlib

### GUI

- PyQt6

### Data Source

FastF1 is used to access Formula 1 timing and telemetry data.

## Project Structure

```text
f1-car-stability-optimization-tool/
│
├── charlotte/
│   ├── assets/
│   │   ├── cars/
│   │   │   └── hologram_top.png
│   │   │
│   │   └── drivers/
│   │       ├── driver_alb.png.jpg
│   │       ├── driver_alo.png.jpg
│   │       ├── driver_bot.png.jpg
│   │       ├── driver_col.png.jpg
│   │       ├── driver_gas.png.jpg
│   │       ├── driver_ham.png
│   │       ├── driver_hul.png.jpg
│   │       ├── driver_lando.png.jpg
│   │       ├── driver_law.png.jpg
│   │       ├── driver_lec.png.jpg
│   │       ├── driver_mag.png.jpg
│   │       ├── driver_oco.png.jpg
│   │       ├── driver_per.png.jpg
│   │       ├── driver_pia.png.jpg
│   │       ├── driver_ric.png.jpg
│   │       ├── driver_rus.png.jpg
│   │       ├── driver_sai.png.jpg
│   │       ├── driver_sar.png.jpg
│   │       ├── driver_str.png.jpg
│   │       ├── driver_tsu.png.jpg
│   │       ├── driver_ver.png
│   │       └── driver_zho.png.jpg
│   │
│   ├── core/
│   │   ├── analysis_engine.py
│   │   ├── app_state.py
│   │   └── telemetry_adapter.py
│   │
│   ├── styles/
│   │   └── theme.qss
│   │
│   └── ui/
│       ├── main_window.py
│       ├── tab_charlotte.py
│       ├── tab_driver_dashboard.py
│       ├── tab_hologram.py
│       ├── tab_race_selection.py
│       ├── tab_recommendations.py
│       ├── tab_telemetry_analysis.py
│       └── widgets.py
│
├── screenshots/
│   ├── 01-race-selection.png
│   ├── 02-telemetry-analysis.png
│   ├── 03-engineering-dashboard.png
│   ├── 04-rear-tyre-diagnosis.png
│   ├── 05-hamilton-diagnosis.png
│   └── 06-driver-comparison.png
│
├── main.py
├── requirements.txt
├── test_driver_portraits.py
├── .gitignore
└── README.md
Main Components
Analysis Engine

The analysis engine processes telemetry data and calculates vehicle stability-related metrics.

Telemetry Adapter

The telemetry adapter handles the loading and preparation of Formula 1 telemetry data.

Application State

The application state manages selected drivers, races, sessions, and analysis information across the application.

Driver Dashboard

The driver dashboard presents driver-specific performance and telemetry information.

Telemetry Analysis

The telemetry analysis interface displays telemetry data and performance-related visualizations.

Recommendations

The recommendation module converts analysis results into engineering-oriented recommendations.

Hologram

The hologram interface provides a visual representation of the vehicle as part of the digital engineering workstation.

Stability Analysis

CHARLOTTE evaluates vehicle stability using telemetry-derived indicators.

The system can analyze:

Speed variation
Throttle behavior
Braking behavior
Steering behavior
Oscillation patterns
Driver-specific performance characteristics

A stability score is generated from the analyzed telemetry characteristics.

The purpose of the score is to provide an interpretable indication of vehicle behavior rather than simply displaying raw telemetry values.

Driver Comparison

CHARLOTTE allows telemetry and performance characteristics to be compared between drivers.

This can help identify differences in:

Driving behavior
Cornering behavior
Braking behavior
Throttle application
Vehicle stability indicators
Engineering Recommendations

The recommendation system interprets the analysis results and presents engineering-oriented suggestions.

The recommendations are intended to help users understand possible areas of vehicle behavior that may require attention.

User Interface

CHARLOTTE uses a dark motorsport-inspired engineering interface.

The interface includes:

Race selection
Driver selection
Telemetry analysis
Driver dashboard
Stability analysis
Recommendations
Vehicle hologram visualization

The application is designed to present complex telemetry information in a way that can be understood by both technical and non-technical users.

Application Screenshots
Race Selection

The race selection interface allows users to select the Formula 1 season, race, and session for telemetry analysis.

Telemetry Analysis

The telemetry analysis interface presents vehicle performance data and telemetry-derived indicators for engineering analysis.

CHARLOTTE Engineering Dashboard

The engineering dashboard provides a consolidated view of vehicle stability, telemetry indicators, and engineering analysis results.

Rear Tyre Diagnosis

The diagnostic interface presents engineering-oriented analysis of rear tyre and vehicle stability behavior.

Hamilton Brake System Diagnosis

The diagnostic interface demonstrates driver-specific engineering analysis using telemetry-derived indicators.

Driver Comparison

The driver comparison interface allows telemetry and performance characteristics to be compared between drivers.

Installation

Clone the repository:

git clone https://github.com/SherlinAngelina/f1-car-stability-optimization-tool.git

Move into the project directory:

cd f1-car-stability-optimization-tool

Create a virtual environment:

python -m venv venv

Activate the virtual environment on Windows PowerShell:

.\venv\Scripts\Activate.ps1

Install the required dependencies:

pip install -r requirements.txt
Running CHARLOTTE

After activating the virtual environment, run:

python main.py

The CHARLOTTE application window should launch.

Requirements

The project requires Python and the packages specified in requirements.txt.

Main Dependencies
PyQt6
FastF1
Pandas
NumPy
Matplotlib
Scikit-learn
FastF1 Data

CHARLOTTE uses FastF1 to obtain Formula 1 timing and telemetry information.

FastF1 may download and cache data locally when sessions are loaded.

The local FastF1 cache is excluded from Git using .gitignore.

Git and Repository

Repository:

https://github.com/SherlinAngelina/f1-car-stability-optimization-tool

The repository contains the source code, application assets, styling, configuration, screenshots, and documentation required to run and understand the project.

Generated files, Python cache files, virtual environments, FastF1 cache data, IDE configuration files, and temporary debug logs are excluded using .gitignore.

Project Status

CHARLOTTE is an implemented Formula 1 telemetry analysis application.

The current version includes:

PyQt6 graphical interface
Formula 1 telemetry integration
Driver selection
Race and session selection
Telemetry analysis
Stability analysis
Driver dashboard
Engineering recommendations
Vehicle hologram visualization
Driver portrait assets
Motorsport-inspired interface
Application screenshots and documentation
Future Improvements

Potential future improvements include:

More advanced vehicle dynamics modelling
Additional telemetry parameters
Improved instability detection
Machine learning-based stability prediction
More detailed suspension modelling
Expanded driver comparison
Additional circuit visualizations
Automated engineering reports
More advanced AI-assisted race engineering analysis
Author

Sherlin Angelina A

MCA Student

Project: F1 Car Stability Optimization Tool Using Telemetry Data Analysis