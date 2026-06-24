# Fake Resume Detector
## Project Description

Fake Resume Detector is a web application that verifies whether the projects mentioned in a candidate's resume actually exist in their GitHub profile.

The system extracts project details from the resume and compares them with GitHub repositories using RapidFuzz and LLM-based analysis.

## Technologies Used

- Python
- Streamlit
- Selenium
- RapidFuzz
- Groq LLM
- PDFMiner
- PyMuPDF

## Files

app.py - Main Streamlit Application

resume_verify.py - Resume Parsing and Verification Logic

requirements.txt - Required Libraries

README.md - Project Documentation

## Run Project

pip install -r requirements.txt

streamlit run app.py