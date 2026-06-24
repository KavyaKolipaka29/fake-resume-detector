import os
import re
import ast
import streamlit as st
import tempfile

from resume_verify import (
    extract_text_from_pdf,
    extract_github_link,
    scrape_github_data,
    scrape_readmes_from_pdf,
    extract_projects_from_text,
    classify_resume
)

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_groq import ChatGroq
from rapidfuzz import fuzz

load_dotenv()

st.set_page_config(page_title="Fake Resume Detector")
st.title("Fake Resume Detector")

uploaded_file = st.file_uploader("Upload Resume (PDF)", type=["pdf"])

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = "llama-3.1-8b-instant"
MAX_READMES = int(os.getenv("MAX_READMES", "8"))
MAX_CHARS_PER_README = int(os.getenv("MAX_CHARS_PER_README", "2500"))

def parse_llm_list_literal(raw: str) -> list[str]:
    try:
        s = raw.strip()
        if s.startswith("```"):
            s = s.strip("`").strip()
        data = ast.literal_eval(s)
        if isinstance(data, list):
            return list({item.strip().lower() for item in data if isinstance(item, str) and item.strip()})
    except Exception:
        try:
            l = raw.find("["); r = raw.rfind("]")
            if l != -1 and r != -1:
                fragment = raw[l:r+1]
                data = ast.literal_eval(fragment)
                if isinstance(data, list):
                    return list({item.strip().lower() for item in data if isinstance(item, str) and item.strip()})
        except Exception:
            pass
    return []

def match_resume_vs_repos(resume_projects: list[str], repo_names: list[str]) -> int:
    if not resume_projects:
        return 0
    matched = 0
    for rp in resume_projects:
        for repo in repo_names:
            if fuzz.partial_ratio(rp.lower(), repo.lower()) >= 80:
                matched += 1
                break
    return round(100 * matched / len(resume_projects))

def match_resume_vs_llm_projects(resume_projects: list[str], llm_projects: list[str]) -> int:
    if not resume_projects:
        return 0
    matched = 0
    for rp in resume_projects:
        for lp in llm_projects:
            if fuzz.partial_ratio(rp.lower(), lp.lower()) >= 80:
                matched += 1
                break
    return round((matched / len(resume_projects))*100)

if uploaded_file:
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(uploaded_file.read())
        resume_path = tmp.name

    st.success("Resume uploaded")

    github_url = extract_github_link(resume_path)
    if not github_url:
        st.error("No GitHub link found in the resume")
        st.stop()
    st.write(f"**GitHub URL found:** {github_url}")

    resume_text = extract_text_from_pdf(resume_path)
    resume_projects = extract_projects_from_text(resume_text)

    st.write("**Projects (resume):**", resume_projects if resume_projects else "None")

    github_data = scrape_github_data(github_url) or {"repo_names": [], "activity": "No activity"}
    repo_names_profile = github_data.get("repo_names", [])

    readmes_list = scrape_readmes_from_pdf(resume_path) or []
    if readmes_list:
        st.write(f"Repos scanned: {len(readmes_list)}, READMEs found: {sum(1 for r in readmes_list if r)}")
    else:
        st.warning("No READMEs found.")

    baseline_project_match = match_resume_vs_repos(resume_projects, repo_names_profile)

    st.subheader("Baseline Match % (resume vs repo names)")
    st.metric("Projects", f"{baseline_project_match}%")

    # Initial classification (before LLM)
    classification = classify_resume(baseline_project_match)
    st.success(f"{classification} (Baseline Score: {baseline_project_match}%)")

    st.subheader("LLM Analysis (Projects)")
    if GROQ_API_KEY and readmes_list:
        if st.button("Run LLM project analysis"):
            filtered = [r.strip() for r in readmes_list if r and r.strip()]
            limited = filtered[:MAX_READMES]
            truncated = [r[:MAX_CHARS_PER_README] for r in limited]
            joined_readmes = "\n\n-----\n\n".join(truncated)

            system_instructions = (
                "You are an assistant. Extract only project names or titles "
                "from the README texts. Return strictly a Python list of lowercase strings."
            )
            user_prompt = f"Here are the README texts:\n\n{joined_readmes}"

            llm = ChatGroq(api_key=GROQ_API_KEY, model_name=GROQ_MODEL, temperature=0)
            prompt = ChatPromptTemplate.from_messages([("system", system_instructions), ("user", "{input}")])
            chain = prompt | llm | StrOutputParser()
            llm_output = chain.invoke({"input": user_prompt})

            st.subheader("LLM extracted projects")
            st.code(llm_output, language="python")

            llm_projects = parse_llm_list_literal(llm_output)
            st.write("LLM projects:", llm_projects)

            resume_vs_llm_project_match = match_resume_vs_llm_projects(resume_projects, llm_projects)
            st.subheader("LLM Match % (resume vs README projects)")
            st.metric("Resume vs LLM Projects", f"{resume_vs_llm_project_match}%")

            # Combine both scores
            final_score = round((baseline_project_match + resume_vs_llm_project_match) / 2)
            final_classification = classify_resume(final_score)
            st.success(f"{final_classification} (Final Score: {final_score}%)")
    elif not GROQ_API_KEY:
        st.info("Set GROQ_API_KEY in .env to enable LLM analysis.")