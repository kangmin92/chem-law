# ==============================================================================
# 🧪 공공데이터 기반 화공안전 법규 교차 검토 웹앱 (산업안전지도사 1인 회사 현장용)
# 기술 스택: Streamlit + Neon(PostgreSQL/SQLAlchemy) + 국가법령정보센터/공공데이터 API + Gemini API
# 실행 명령어: python -m streamlit run app.py
# ==============================================================================

# ------------------------------------------------------------------------------
# [블록 1] 도구함 열기 (필요한 라이브러리 불러오기)
# 비유: 현장 출장 전, 법전 조회용 단말기(requests), 문서 해독기(json/xml/bs4),
#       클라우드 서류함 열쇠(sqlalchemy), AI 서기(genai)를 가방에서 꺼내는 단계입니다.
# ------------------------------------------------------------------------------
from datetime import date, datetime, timedelta, timezone
import difflib
import hmac
import html
import json
import random
import re
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, unquote
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup
import google.generativeai as genai
import requests
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
import streamlit as st
import streamlit.components.v1 as components

# Gemini API에서 발생하는 HTTP 오류(429, 503 등)를 정확히 잡아내기 위한 예외 모듈
try:
    from google.api_core import exceptions as google_exceptions
except ImportError:
    google_exceptions = None

# 한국 표준시(KST, UTC+9): 해외 클라우드 서버에서도 항상 한국 날짜 기준으로 동작하게 합니다.
KST = timezone(timedelta(hours=9))


# ------------------------------------------------------------------------------
# [블록 2] 스마트폰 화면 규격 맞추기 & 모바일 최적화 CSS
# 비유: 넓은 PC 모니터가 아닌 스마트폰 세로 화면에 맞춰 버튼은 큼직하게,
#       넓은 법령 비교표는 손가락으로 좌우 스크롤할 수 있게 인테리어하는 단계입니다.
# ------------------------------------------------------------------------------
st.set_page_config(
    page_title="공공데이터 화공안전 법규 검토",
    page_icon="🧪",
    layout="centered",
    initial_sidebar_state="collapsed",
)

MOBILE_CSS = """
<style>
    /* Streamlit 상단 고정 헤더바와 겹쳐 제목 윗부분이 잘리지 않도록 padding-top을 넉넉히 확보 */
    .block-container {
        padding-top: 3.8rem !important;
        padding-bottom: 3rem;
        padding-left: 1rem;
        padding-right: 1rem;
        max-width: 780px;
    }
    .app-header-title {
        margin-top: 0.2rem;
        margin-bottom: 0.2rem;
        line-height: 1.35;
    }
    div.stButton > button, div.stFormSubmitButton > button, div.stDownloadButton > button {
        min-height: 48px;
        font-size: 1.02rem;
        font-weight: 600;
        border-radius: 10px;
    }
    /* 모바일에서 3법 교차 검토표와 구법/신법 비교표가 깨지지 않고 가로 스크롤되도록 처리 */
    .stMarkdown table {
        display: block;
        overflow-x: auto;
        white-space: nowrap;
        width: 100%;
    }
    /* 원문 보관함 및 상세 원문 뷰어: 차분한 제목 크기(1.06~1.22rem)와 독립 스크롤 박스 */
    .reg-scroll-box {
        background-color: #ffffff;
        border: 1px solid #cbd5e1;
        border-radius: 10px;
        padding: 0.95rem 1.05rem;
        max-height: 430px;
        overflow-y: auto;
        font-size: 0.94rem;
        line-height: 1.65;
        color: #1e293b;
        word-break: keep-all;
        overflow-wrap: break-word;
    }
    .reg-h1 {
        font-size: 1.2rem;
        font-weight: 700;
        line-height: 1.4;
        color: #0f172a;
        margin: 0.15rem 0 0.55rem 0;
        padding-bottom: 0.35rem;
        border-bottom: 1px solid #e2e8f0;
    }
    .reg-h2 {
        font-size: 1.12rem;
        font-weight: 700;
        line-height: 1.42;
        color: #1e293b;
        margin: 0.75rem 0 0.4rem 0;
    }
    .reg-h3 {
        font-size: 1.04rem;
        font-weight: 700;
        line-height: 1.45;
        color: #1d4ed8;
        margin: 0.65rem 0 0.3rem 0;
    }
    .reg-para {
        margin: 0.25rem 0;
    }
    .reg-hr {
        border: none;
        border-top: 1px solid #e2e8f0;
        margin: 0.6rem 0;
    }
    /* ASCII 별표·서식 깨짐 방지용 고정폭 독립 스크롤 박스 */
    .reg-ascii-box {
        font-family: "D2Coding", "NanumGothicCoding", Consolas, "Courier New", monospace;
        font-size: 0.84rem;
        line-height: 1.55;
        background-color: #f8fafc;
        border: 1px solid #cbd5e1;
        border-radius: 8px;
        padding: 0.8rem 0.95rem;
        margin: 0.5rem 0;
        max-height: 420px;
        overflow-y: auto;
        overflow-x: auto;
        white-space: pre-wrap;
        word-break: break-word;
        color: #1e293b;
    }
    /* 파이프(|/│) 구분 별표 행을 정형화된 반응형 HTML 표로 표시 */
    .reg-table-wrap {
        width: 100%;
        overflow-x: auto;
        max-height: 420px;
        overflow-y: auto;
        margin: 0.5rem 0;
        border: 1px solid #cbd5e1;
        border-radius: 8px;
    }
    .reg-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.88rem;
        line-height: 1.5;
        background-color: #ffffff;
    }
    .reg-table th {
        background-color: #f1f5f9;
        color: #0f172a;
        font-weight: 700;
        text-align: left;
        padding: 0.5rem 0.65rem;
        border: 1px solid #cbd5e1;
        white-space: normal;
    }
    .reg-table td {
        padding: 0.45rem 0.65rem;
        border: 1px solid #e2e8f0;
        vertical-align: top;
        white-space: normal;
        word-break: break-word;
    }
    .reg-table tr:nth-child(even) td {
        background-color: #f8fafc;
    }
    mark.kw-hl {
        background-color: #fff3a8;
        color: #0f172a;
        padding: 0 2px;
        border-radius: 2px;
        font-weight: 600;
    }
    /* PDF 스타일 별표 구조화 렌더링(공통사항 계층 + 개별사항 카드/2단 레이아웃) */
    .annex-major-head {
        font-size: 1.08rem;
        font-weight: 700;
        color: #0f172a;
        background-color: #eff6ff;
        border-left: 4px solid #2563eb;
        padding: 0.4rem 0.7rem;
        border-radius: 0 6px 6px 0;
        margin: 0.75rem 0 0.45rem 0;
        line-height: 1.4;
    }
    .annex-sub-head {
        font-size: 0.97rem;
        font-weight: 700;
        color: #1e3a8a;
        margin: 0.55rem 0 0.25rem 0;
        line-height: 1.45;
    }
    .annex-sub-item {
        margin: 0.28rem 0 0.28rem 0.35rem;
        line-height: 1.6;
    }
    .annex-num-item {
        margin: 0.22rem 0 0.22rem 1.05rem;
        line-height: 1.6;
    }
    .annex-alpha-item {
        margin: 0.2rem 0 0.2rem 1.85rem;
        line-height: 1.58;
        color: #334155;
    }
    .annex-note-box {
        background-color: #fffbeb;
        border-left: 3px solid #f59e0b;
        border-radius: 0 6px 6px 0;
        padding: 0.45rem 0.7rem;
        margin: 0.45rem 0 0.35rem 0.2rem;
        font-size: 0.89rem;
        line-height: 1.55;
        color: #475569;
    }
    .annex-card {
        border: 1px solid #cbd5e1;
        border-radius: 10px;
        background-color: #ffffff;
        margin: 0.65rem 0;
        overflow: hidden;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }
    .annex-card-head {
        background-color: #f1f5f9;
        border-bottom: 1px solid #cbd5e1;
        padding: 0.5rem 0.8rem;
        font-size: 1.02rem;
        font-weight: 700;
        color: #0f172a;
        line-height: 1.4;
    }
    .annex-card-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
        gap: 0.65rem;
        padding: 0.7rem 0.8rem;
    }
    .annex-card-pane {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 8px;
        padding: 0.6rem 0.75rem;
        font-size: 0.9rem;
        line-height: 1.6;
    }
    .annex-pane-title {
        font-size: 0.93rem;
        font-weight: 700;
        color: #1d4ed8;
        margin-bottom: 0.35rem;
        padding-bottom: 0.25rem;
        border-bottom: 1px dashed #cbd5e1;
    }
    /* [별표 13] 유해·위험물질 규정량 전용 4열 표 & 비고(1~8번) 스타일 */
    .annex13-table th:nth-child(1),
    .annex13-table td:nth-child(1) {
        width: 52px;
        text-align: center;
        font-weight: 700;
        color: #334155;
    }
    .annex13-table td:nth-child(2) {
        font-weight: 600;
        color: #0f172a;
        min-width: 150px;
    }
    .annex13-table td:nth-child(3) {
        font-family: "D2Coding", Consolas, "Courier New", monospace;
        font-size: 0.84rem;
        color: #334155;
        min-width: 130px;
    }
    .annex13-table td:nth-child(4) {
        font-weight: 700;
        color: #1d4ed8;
        min-width: 120px;
    }
    .annex13-notes-section {
        margin-top: 0.85rem;
        padding: 0.75rem 0.9rem;
        background-color: #fffbeb;
        border: 1px solid #fde68a;
        border-left: 4px solid #f59e0b;
        border-radius: 0 8px 8px 0;
        font-size: 0.9rem;
        line-height: 1.62;
        color: #1e293b;
    }
    .annex13-notes-title {
        font-size: 0.98rem;
        font-weight: 700;
        color: #92400e;
        margin-bottom: 0.45rem;
        padding-bottom: 0.25rem;
        border-bottom: 1px dashed #fcd34d;
    }
    .annex13-note-item {
        margin: 0.3rem 0;
    }
    .annex13-note-sub {
        margin: 0.2rem 0 0.2rem 1.25rem;
        color: #334155;
    }
    .annex13-formula-box {
        font-family: "D2Coding", Consolas, "Courier New", monospace;
        background-color: #ffffff;
        border: 1px solid #fcd34d;
        border-radius: 6px;
        padding: 0.4rem 0.65rem;
        margin: 0.3rem 0 0.3rem 1.25rem;
        font-size: 0.86rem;
        color: #0f172a;
        white-space: pre-wrap;
    }
    /* 모바일(갤럭시 S25+ 등) 탭 바 및 개정현황 요약 카드·표 가독성 최적화 */
    div[data-testid="stTabs"] [role="tablist"] {
        gap: 0.35rem;
        overflow-x: auto;
        overflow-y: hidden;
        flex-wrap: nowrap;
        -webkit-overflow-scrolling: touch;
        scrollbar-width: none;
        padding-bottom: 0.25rem;
    }
    div[data-testid="stTabs"] [role="tablist"]::-webkit-scrollbar {
        display: none;
    }
    div[data-testid="stTabs"] button[data-baseweb="tab"] {
        white-space: nowrap !important;
        flex-shrink: 0 !important;
        padding: 0.45rem 0.72rem !important;
        font-size: 0.9rem !important;
        font-weight: 600 !important;
        border-radius: 8px 8px 0 0;
    }
    .status-kpi-grid {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 0.45rem;
        margin: 0.35rem 0 0.65rem 0;
    }
    .status-kpi-card {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 0.5rem 0.6rem;
        text-align: center;
    }
    .status-kpi-card.warn {
        background-color: #fffbeb;
        border-color: #f59e0b;
    }
    .status-kpi-label {
        font-size: 0.76rem;
        color: #64748b;
        margin-bottom: 0.15rem;
        white-space: nowrap;
    }
    .status-kpi-value {
        font-size: 1.05rem;
        font-weight: 700;
        color: #0f172a;
        line-height: 1.25;
    }
    .status-kpi-card.warn .status-kpi-value {
        color: #b45309;
    }
    .update-badge-inline {
        display: inline-block;
        background-color: #fef3c7;
        color: #92400e;
        border: 1px solid #f59e0b;
        border-radius: 6px;
        padding: 0.12rem 0.48rem;
        font-size: 0.82rem;
        font-weight: 700;
    }
    div[data-testid="stDataFrame"] {
        margin-top: 0.2rem;
        margin-bottom: 0.5rem;
    }
    /* 개정내용 분석 카드 및 신·구법 대비표 모바일 반응형 스타일 */
    .amend-meta-box {
        background-color: #f8fafc;
        border: 1px solid #cbd5e1;
        border-radius: 10px;
        padding: 0.65rem 0.8rem;
        margin: 0.35rem 0 0.6rem 0;
        font-size: 0.86rem;
        line-height: 1.55;
        color: #1e293b;
        word-break: keep-all;
        overflow-wrap: anywhere;
    }
    .amend-stat-bar {
        display: flex;
        flex-wrap: wrap;
        gap: 0.35rem;
        margin: 0.35rem 0 0.55rem 0;
    }
    .amend-table-wrap {
        width: 100%;
        max-width: 100%;
        overflow-x: auto;
        max-height: 540px;
        overflow-y: auto;
        border: 1px solid #cbd5e1;
        border-radius: 10px;
        margin: 0.45rem 0 0.6rem 0;
        background-color: #ffffff;
        -webkit-overflow-scrolling: touch;
    }
    .stMarkdown table.amend-table,
    table.amend-table {
        display: table !important;
        table-layout: fixed !important;
        width: 100% !important;
        border-collapse: collapse !important;
        white-space: normal !important;
        font-size: 0.92rem !important;
        font-weight: 400 !important;
        line-height: 1.56 !important;
        letter-spacing: normal !important;
        color: #111827 !important;
        background-color: #ffffff !important;
        opacity: 1 !important;
        -webkit-font-smoothing: antialiased;
        text-rendering: optimizeLegibility;
        margin: 0 !important;
    }
    .amend-table col.col-no {
        width: 18%;
    }
    .amend-table col.col-type {
        width: 9%;
    }
    .amend-table col.col-old,
    .amend-table col.col-new {
        width: 36.5%;
    }
    .amend-table th {
        position: sticky;
        top: 0;
        z-index: 2;
        background-color: #f1f5f9 !important;
        color: #0f172a !important;
        font-size: 0.88rem !important;
        font-weight: 700 !important;
        text-align: left;
        padding: 0.5rem 0.5rem;
        border-bottom: 1px solid #cbd5e1;
        border-right: 1px solid #e2e8f0;
        white-space: nowrap;
        opacity: 1 !important;
    }
    .amend-table td {
        padding: 0.5rem 0.5rem;
        border-bottom: 1px solid #e2e8f0;
        border-right: 1px solid #e2e8f0;
        vertical-align: top;
        color: #111827 !important;
        background-color: #ffffff !important;
        opacity: 1 !important;
        word-break: keep-all;
        overflow-wrap: break-word;
    }
    .amend-table tbody tr:nth-child(even) td {
        background-color: #fcfcfd !important;
    }
    .amend-table th:nth-child(1),
    .amend-col-no {
        width: 18%;
        font-size: 0.86rem !important;
        font-weight: 700 !important;
        color: #0f172a !important;
        line-height: 1.45 !important;
    }
    .amend-no-inner {
        display: -webkit-box;
        -webkit-line-clamp: 4;
        -webkit-box-orient: vertical;
        overflow: hidden;
        text-overflow: ellipsis;
        word-break: keep-all;
        overflow-wrap: break-word;
    }
    .amend-table th:nth-child(2),
    .amend-col-type {
        width: 9%;
        min-width: 72px;
        text-align: center !important;
        padding-left: 0.25rem !important;
        padding-right: 0.25rem !important;
    }
    .amend-table th:nth-child(3),
    .amend-table th:nth-child(4),
    .amend-col-text {
        width: 36.5%;
        color: #111827 !important;
        opacity: 1 !important;
    }
    .amend-cell-scroll {
        max-height: 220px;
        overflow-y: auto;
        white-space: normal !important;
        word-break: keep-all;
        overflow-wrap: break-word;
        padding-right: 0.2rem;
        color: #111827 !important;
        font-size: 0.92rem !important;
        font-weight: 400 !important;
        line-height: 1.56 !important;
        letter-spacing: normal !important;
        opacity: 1 !important;
        -webkit-font-smoothing: antialiased;
    }
    /* 개정 후(신법 DB) 셀에서 개정 전과 달라진 구간(추가·수정) 강조 스타일 */
    .diff-added {
        background-color: #dcfce7 !important;
        color: #0f172a !important;
        padding: 0.04rem 0.22rem;
        border-radius: 4px;
        border-bottom: 1.5px solid #22c55e;
        font-weight: 500 !important;
        opacity: 1 !important;
        box-decoration-break: clone;
        -webkit-box-decoration-break: clone;
    }
    .diff-added mark.kw-hl {
        background-color: #fde047 !important;
        color: #0f172a !important;
        border: 1px solid #eab308;
    }
    .diff-legend-note {
        font-size: 0.82rem;
        color: #334155;
        margin: 0.1rem 0 0.35rem 0;
        line-height: 1.45;
    }
    .diff-badge {
        display: inline-block;
        padding: 0.14rem 0.42rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 700;
        white-space: nowrap;
        opacity: 1 !important;
    }
    .diff-badge-rev {
        background-color: #fef3c7;
        color: #92400e;
        border: 1px solid #f59e0b;
    }
    .diff-badge-add {
        background-color: #dcfce7;
        color: #166534;
        border: 1px solid #22c55e;
    }
    .diff-badge-del {
        background-color: #fee2e2;
        color: #991b1b;
        border: 1px solid #ef4444;
    }
    .diff-badge-same {
        background-color: #f1f5f9;
        color: #334155;
        border: 1px solid #cbd5e1;
    }
    .amend-empty-box {
        padding: 0.85rem;
        border: 1px dashed #cbd5e1;
        border-radius: 8px;
        color: #334155;
        font-size: 0.9rem;
        text-align: center;
        background-color: #f8fafc;
    }
    @media (max-width: 768px) {
        .stMarkdown table.amend-table,
        table.amend-table {
            min-width: 680px !important;
            font-size: 0.92rem !important;
            color: #111827 !important;
        }
        .amend-table col.col-no,
        .amend-table th:nth-child(1),
        .amend-col-no {
            width: 19% !important;
            min-width: 118px;
        }
        .amend-table col.col-type,
        .amend-table th:nth-child(2),
        .amend-col-type {
            width: 10% !important;
            min-width: 68px;
        }
        .amend-table col.col-old,
        .amend-table col.col-new,
        .amend-table th:nth-child(3),
        .amend-table th:nth-child(4),
        .amend-col-text {
            width: 35.5% !important;
            min-width: 240px;
        }
        .amend-table th,
        .amend-table td {
            padding: 0.42rem 0.42rem;
        }
        .amend-cell-scroll {
            max-height: 200px;
            color: #111827 !important;
            font-size: 0.92rem !important;
            font-weight: 400 !important;
            line-height: 1.56 !important;
            letter-spacing: normal !important;
            opacity: 1 !important;
            -webkit-font-smoothing: antialiased;
        }
    }
    @media (max-width: 640px) {
        .block-container {
            padding-top: 3.35rem !important;
            padding-left: 0.65rem !important;
            padding-right: 0.65rem !important;
        }
        .app-header-title {
            font-size: 1.22rem !important;
        }
        div[data-testid="stTabs"] button[data-baseweb="tab"] {
            padding: 0.4rem 0.62rem !important;
            font-size: 0.84rem !important;
        }
        div.stButton > button, div.stFormSubmitButton > button, div.stDownloadButton > button {
            min-height: 44px;
            font-size: 0.94rem;
        }
    }
</style>
"""
st.markdown(MOBILE_CSS, unsafe_allow_html=True)


# ------------------------------------------------------------------------------
# [블록 3] 비밀 금고(.streamlit/secrets.toml) 읽기 및 점검 함수
# 비유: 출근하자마자 금고에서 API 열쇠와 DB 접속 주소가 제대로 들어 있는지 확인합니다.
# ------------------------------------------------------------------------------
def get_secret(key: str, default: str = "") -> str:
    """secrets.toml에서 설정값을 안전하게 읽어오는 도우미 함수입니다."""
    try:
        return str(st.secrets.get(key, default)).strip()
    except Exception:
        return default


def validate_core_secrets() -> List[str]:
    """앱 실행에 반드시 필요한 핵심 키가 비어 있거나 예시 문구 그대로인지 확인합니다."""
    required = ["APP_PASSWORD", "NEON_DATABASE_URL", "GEMINI_API_KEY"]
    missing = []
    for key in required:
        val = get_secret(key)
        if not val or "여기에_" in val or "ep-xxxx" in val:
            missing.append(key)
    return missing


# ------------------------------------------------------------------------------
# [블록 4] 1인 전용 단독 로그인 화면 (사무실 현관문 도어락)
# 비유: 외부인이 내 고객사 정보와 유료 API를 쓰지 못하도록 나만 아는 암호로 잠급니다.
# ------------------------------------------------------------------------------
def render_login_gate() -> bool:
    """로그인 성공 시 True, 아직 미인증 상태면 로그인 화면을 띄우고 False를 반환합니다."""
    if st.session_state.get("authenticated", False):
        return True

    st.title("🔒 화공안전 법규 교차 검토")
    st.caption("공공데이터 원문 기반 · 산업안전지도사 전용 모바일 웹앱")

    with st.container(border=True):
        st.subheader("단독 접속 인증")
        with st.form("login_form"):
            entered_pw = st.text_input(
                "접속 암호",
                type="password",
                placeholder="secrets.toml에 설정한 APP_PASSWORD 입력",
            )
            submitted = st.form_submit_button("🔓 입장하기", type="primary", use_container_width=True)

        if submitted:
            correct_pw = get_secret("APP_PASSWORD")
            # hmac.compare_digest: 문자열을 안전하게 비교하여 타이밍 공격을 예방합니다.
            if entered_pw and hmac.compare_digest(entered_pw, correct_pw):
                st.session_state["authenticated"] = True
                st.rerun()
            else:
                st.error("암호가 일치하지 않습니다. 다시 입력해 주세요.")

    st.info("💡 스마트폰 브라우저에서 '홈 화면에 추가'를 해두면 현장에서 앱처럼 바로 열 수 있습니다.")
    return False


# ------------------------------------------------------------------------------
# [블록 5] Neon (PostgreSQL) 데이터베이스 연동 모듈 (SQLAlchemy + psycopg2)
# 비유: 검토가 끝난 보고서를 보관하고 꺼내 보는 '클라우드 철제 서류 캐비닛'입니다.
#       Neon은 일정 시간 쉬면 절전 모드에 들어가므로 pool_pre_ping=True로
#       서류를 넣기 전 문이 열려 있는지 먼저 톡톡 두드려 확인합니다.
# ------------------------------------------------------------------------------
def normalize_neon_url(raw_url: str) -> str:
    """
    Neon 콘솔에서 복사한 접속 주소를 SQLAlchemy + psycopg2가 좋아하는 형태로 자동 정리합니다.
    (예: postgres:// -> postgresql+psycopg2:// 변환, sslmode=require 보정)
    """
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)

    if "sslmode=" not in url:
        separator = "&" if "?" in url else "?"
        url = f"{url}{separator}sslmode=require"
    return url


@st.cache_resource(show_spinner=False)
def get_neon_engine(db_url: str) -> Engine:
    """
    Neon PostgreSQL 연결 엔진을 생성하고 앱 전체에서 재사용(캐싱)합니다.
    최초 연결 시 compliance_logs 테이블이 없으면 자동으로 만들어 줍니다.
    """
    engine = create_engine(
        normalize_neon_url(db_url),
        pool_pre_ping=True,   # 절전 후 끊긴 연결을 자동 복구하는 필수 안전장치
        pool_recycle=300,     # 5분마다 오래된 연결을 신선하게 교체
        pool_size=3,
        max_overflow=2,
    )
    init_sql = text(
        """
        CREATE TABLE IF NOT EXISTS compliance_logs (
            id SERIAL PRIMARY KEY,
            client_name TEXT NOT NULL,
            review_date DATE NOT NULL DEFAULT CURRENT_DATE,
            chemical_name TEXT NOT NULL,
            handling_volume TEXT NOT NULL,
            process_overview TEXT NOT NULL,
            raw_public_data TEXT,
            report_markdown TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        CREATE INDEX IF NOT EXISTS idx_compliance_logs_client_date
            ON compliance_logs (client_name, review_date DESC);

        CREATE TABLE IF NOT EXISTS saved_regulations (
            id SERIAL PRIMARY KEY,
            source TEXT,
            category TEXT,
            doc_key TEXT UNIQUE,
            title TEXT NOT NULL,
            promulgation_info TEXT,
            source_url TEXT,
            full_text TEXT,
            user_memo TEXT,
            saved_at TIMESTAMP DEFAULT NOW(),
            last_checked_at TIMESTAMP,
            update_needed BOOLEAN DEFAULT FALSE,
            latest_notice TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_saved_regulations_saved_at
            ON saved_regulations (saved_at DESC);

        ALTER TABLE saved_regulations ADD COLUMN IF NOT EXISTS last_checked_at TIMESTAMP;
        ALTER TABLE saved_regulations ADD COLUMN IF NOT EXISTS update_needed BOOLEAN DEFAULT FALSE;
        ALTER TABLE saved_regulations ADD COLUMN IF NOT EXISTS latest_notice TEXT;
        ALTER TABLE saved_regulations ADD COLUMN IF NOT EXISTS mst TEXT;
        ALTER TABLE saved_regulations ADD COLUMN IF NOT EXISTS effective_date TEXT;
        ALTER TABLE saved_regulations ADD COLUMN IF NOT EXISTS promulgation_date TEXT;
        ALTER TABLE saved_regulations ADD COLUMN IF NOT EXISTS promulgation_no TEXT;

        CREATE TABLE IF NOT EXISTS previous_regulations (
            id SERIAL PRIMARY KEY,
            source TEXT,
            category TEXT,
            doc_key TEXT,
            mst TEXT,
            version_key TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            effective_date TEXT,
            promulgation_date TEXT,
            promulgation_no TEXT,
            promulgation_info TEXT,
            source_url TEXT,
            full_text TEXT,
            user_memo TEXT,
            archived_reason TEXT,
            saved_at TIMESTAMP DEFAULT NOW()
        );
        CREATE INDEX IF NOT EXISTS idx_previous_regulations_title_eff
            ON previous_regulations (title, effective_date DESC, saved_at DESC);
        CREATE INDEX IF NOT EXISTS idx_previous_regulations_doc_key
            ON previous_regulations (doc_key, saved_at DESC);

        CREATE TABLE IF NOT EXISTS regulation_amendment_analyses (
            id SERIAL PRIMARY KEY,
            doc_key TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            comparison_sig TEXT NOT NULL,
            old_version_label TEXT,
            new_version_label TEXT,
            comparison_json TEXT NOT NULL,
            analysis_markdown TEXT NOT NULL,
            model_name TEXT,
            updated_at TIMESTAMP DEFAULT NOW()
        );
        CREATE INDEX IF NOT EXISTS idx_amendment_analyses_doc_key
            ON regulation_amendment_analyses (doc_key);
        """
    )
    with engine.begin() as conn:
        conn.execute(init_sql)
    return engine


def insert_compliance_log(
    client_name: str,
    review_date: str,
    chemical_name: str,
    handling_volume: str,
    process_overview: str,
    raw_public_data: str,
    report_markdown: str,
) -> int:
    """Neon DB의 compliance_logs 테이블에 검토 이력 1건을 INSERT하고 새 번호(id)를 반환합니다."""
    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    insert_sql = text(
        """
        INSERT INTO compliance_logs (
            client_name, review_date, chemical_name,
            handling_volume, process_overview, raw_public_data, report_markdown
        )
        VALUES (
            :client_name, :review_date, :chemical_name,
            :handling_volume, :process_overview, :raw_public_data, :report_markdown
        )
        RETURNING id;
        """
    )
    # 선택 입력 항목이 비어 있더라도 NOT NULL 제약에 걸리지 않도록 안전한 기본값 적용
    safe_client = client_name.strip() or "미지정(단독 검색)"
    safe_chemical = chemical_name.strip() or "미입력"
    safe_volume = handling_volume.strip() or "미입력"
    safe_process = process_overview.strip() or "미입력"

    with engine.begin() as conn:
        result = conn.execute(
            insert_sql,
            {
                "client_name": safe_client,
                "review_date": review_date,
                "chemical_name": safe_chemical,
                "handling_volume": safe_volume,
                "process_overview": safe_process,
                "raw_public_data": raw_public_data,
                "report_markdown": report_markdown,
            },
        )
        return int(result.scalar_one())


def fetch_compliance_logs(search_client: str = "", limit: int = 30) -> List[Dict[str, Any]]:
    """Neon DB에서 고객사별 과거 검토 이력을 최신순으로 조회합니다."""
    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    if search_client.strip():
        query_sql = text(
            """
            SELECT id, client_name, review_date, chemical_name, handling_volume,
                   process_overview, report_markdown, created_at
            FROM compliance_logs
            WHERE client_name ILIKE :keyword
            ORDER BY review_date DESC, created_at DESC
            LIMIT :limit;
            """
        )
        params = {"keyword": f"%{search_client.strip()}%", "limit": limit}
    else:
        query_sql = text(
            """
            SELECT id, client_name, review_date, chemical_name, handling_volume,
                   process_overview, report_markdown, created_at
            FROM compliance_logs
            ORDER BY review_date DESC, created_at DESC
            LIMIT :limit;
            """
        )
        params = {"limit": limit}

    with engine.connect() as conn:
        rows = conn.execute(query_sql, params).mappings().all()
        return [dict(row) for row in rows]


def delete_compliance_log(log_id: int) -> None:
    """잘못 저장한 이력 1건을 Neon DB에서 삭제합니다."""
    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM compliance_logs WHERE id = :id"), {"id": log_id})


def classify_regulation_group(reg: Dict[str, Any]) -> str:
    """
    저장된 법령·고시·지침 레코드를 모바일 개정현황 표의 5대 표준 구분
    ('법' / '시행령' / '시행규칙' / '고시' / 'KOSHA GUIDE') 중 하나로 분류합니다.
    """
    source = str(reg.get("source") or "").strip()
    category = str(reg.get("category") or "").strip()
    title = str(reg.get("title") or "").strip()
    doc_key = str(reg.get("doc_key") or "").strip().lower()
    src_cat_upper = f"{source} {category}".upper()

    if "KOSHA" in src_cat_upper or "기술지침" in category or doc_key.startswith("kosha_"):
        return "KOSHA GUIDE"

    if (
        doc_key.startswith("admrul_")
        or doc_key.startswith("admbyl_")
        or any(k in category for k in ("고시", "훈령", "예규", "행정규칙"))
        or "행정규칙" in source
    ):
        return "고시"

    if (
        "시행규칙" in title
        or any(k in category for k in ("부령", "총리령", "시행규칙"))
        or title.endswith("규칙")
    ):
        return "시행규칙"

    if "시행령" in title or "대통령령" in category or "시행령" in category:
        return "시행령"

    if any(k in title for k in ("고시", "훈령", "예규")) and not any(k in category for k in ("법률", "대통령령", "부령")):
        return "고시"

    return "법"


def extract_reg_dates(reg: Dict[str, Any]) -> Tuple[str, str]:
    """
    saved_regulations / previous_regulations 행의 전용 컬럼(effective_date, promulgation_date),
    promulgation_info, full_text 상단 헤더, saved_at에서 (시행일, 공포일)을 깔끔하게 추출합니다.
    """
    col_eff = str(reg.get("effective_date") or "").strip()
    col_prom = str(reg.get("promulgation_date") or "").strip()

    prom_info = str(reg.get("promulgation_info") or "").strip()
    full_text = str(reg.get("full_text") or "")
    header_snippet = "\n".join(full_text.splitlines()[:10])
    combined = f"{prom_info}\n{header_snippet}"

    eff_date = col_eff if col_eff and col_eff not in ("-", "확인불가") else ""
    prom_date = col_prom if col_prom and col_prom not in ("-", "확인불가") else ""

    # 1) 시행일 / 제·개정일 추출
    if not eff_date:
        m_eff = re.search(
            r"(?:시행/일자|시행일\s*/\s*발령일|시행일자|시행일|제[·ㆍ]개정일)\s*[:：\*]*\s*(\d{4}-\d{2}-\d{2}|\d{4}\.\d{2}\.\d{2}|\d{4}년\s*제[·ㆍ]개정)",
            combined,
        )
        if m_eff:
            eff_date = m_eff.group(1).replace(".", "-").strip()

    # 2) 공포일 / 발령일 추출 (예: "번호: 제34567호 (2024-06-25)" 또는 "공포일: 2024-06-25")
    if not prom_date:
        m_prom = re.search(
            r"(?:번호|공포[·ㆍ]발령번호|공포번호|발령번호)\s*[:：\*]*[^|\n]*?\((\d{4}-\d{2}-\d{2})\)",
            combined,
        )
        if not m_prom:
            m_prom = re.search(
                r"(?:공포일자|공포일|발령일자|발령일)\s*[:：\*]*\s*(\d{4}-\d{2}-\d{2})",
                combined,
            )
        if m_prom:
            prom_date = m_prom.group(1).strip()
        else:
            m_prom_plain = re.search(
                r"(?:번호|공포[·ㆍ]발령번호)\s*[:：\*]*\s*(\d{4}-\d{2}-\d{2})",
                combined,
            )
            if m_prom_plain:
                prom_date = m_prom_plain.group(1).strip()

    # 3) KOSHA GUIDE 지침코드(예: P-102-2023)에서 연도 보완
    if not eff_date or not prom_date:
        m_code_yr = re.search(r"\b[A-Z]-\d{1,3}-(\d{4})\b", combined)
        if m_code_yr:
            yr_label = f"{m_code_yr.group(1)}년"
            if not eff_date:
                eff_date = yr_label
            if not prom_date:
                prom_date = yr_label

    # 4) 공포일 미확인 시 저장일(saved_at) 보조 표기 (시행일은 실제 날짜가 없으면 '-')
    saved_at_str = str(reg.get("saved_at") or "").strip()[:10]
    if not eff_date:
        eff_date = "-"
    if not prom_date:
        prom_date = f"{saved_at_str}(저장)" if re.match(r"^\d{4}-\d{2}-\d{2}$", saved_at_str) else "-"

    return eff_date, prom_date


def extract_reg_meta_fields(reg: Dict[str, Any]) -> Tuple[str, str, str, str]:
    """
    저장 레코드 또는 검색 항목에서 (mst, effective_date, promulgation_date, promulgation_no)를 안전하게 추출합니다.
    """
    mst = str(reg.get("mst") or reg.get("mst_id") or "").strip()
    doc_key = str(reg.get("doc_key") or "").strip()
    source_url = str(reg.get("source_url") or reg.get("link") or "").strip()

    if not mst and doc_key:
        m_mst = re.match(r"^(?:law|admrul)_mst_(\d+)$", doc_key)
        if m_mst:
            mst = m_mst.group(1)
    if not mst and source_url:
        m_url = re.search(r"(?:lsiSeq|admRulSeq|MST)=(\d+)", source_url, flags=re.IGNORECASE)
        if m_url:
            mst = m_url.group(1)

    eff_date, prom_date = extract_reg_dates(reg)
    if eff_date == "-":
        eff_date = ""
    if prom_date == "-" or "(저장)" in prom_date:
        prom_date = ""

    prom_no = str(reg.get("promulgation_no") or reg.get("prom_no") or "").strip()
    if not prom_no:
        prom_info = str(reg.get("promulgation_info") or "")
        m_no = re.search(r"제(\d+)호", prom_info)
        if m_no:
            prom_no = m_no.group(1)

    return mst, eff_date, prom_date, prom_no


def build_previous_version_key(
    doc_key: str,
    title: str,
    mst: str = "",
    effective_date: str = "",
    promulgation_no: str = "",
) -> str:
    """
    구법 DB(previous_regulations)에서 동일 법령의 여러 구법 차수를 구분하고
    동일 차수 중복 저장을 방지하는 UNIQUE version_key를 생성합니다.
    """
    base = re.sub(r"\s+", "", (doc_key or title or "doc").strip())[:80]
    ver_parts = []
    if (mst or "").strip():
        ver_parts.append(f"mst{(mst or '').strip()}")
    if (effective_date or "").strip() and (effective_date or "").strip() not in ("-", "확인불가"):
        ver_parts.append(f"eff{re.sub(r'[^0-9A-Za-z]', '', str(effective_date))}")
    if (promulgation_no or "").strip():
        ver_parts.append(f"no{re.sub(r'[^0-9A-Za-z]', '', str(promulgation_no))}")
    ver_suffix = "_".join(ver_parts) if ver_parts else "v0"
    return f"prev_{base}_{ver_suffix}"


def upsert_saved_regulation(
    source: str,
    category: str,
    doc_key: str,
    title: str,
    promulgation_info: str,
    source_url: str,
    full_text: str,
    user_memo: str = "",
    mst: str = "",
    effective_date: str = "",
    promulgation_date: str = "",
    promulgation_no: str = "",
) -> Tuple[int, int]:
    """
    신법(현행) 법령·고시·KOSHA GUIDE 전체 원문을 Neon DB의 saved_regulations(신법 DB)에 저장(UPSERT)합니다.
    같은 doc_key가 이미 존재하면 최신 원문과 메타데이터(mst, 시행일, 공포일, 공포번호)로 업데이트하며,
    update_needed를 초기화하고 last_checked_at을 현재 시각으로 갱신합니다.
    반환값: (저장된 행 ID, 저장된 원문 글자 수)
    """
    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    safe_text = full_text or ""
    safe_memo = (user_memo or "").strip()

    inferred_mst, inferred_eff, inferred_prom, inferred_no = extract_reg_meta_fields(
        {
            "doc_key": doc_key,
            "source_url": source_url,
            "promulgation_info": promulgation_info,
            "full_text": safe_text,
            "mst": mst,
            "effective_date": effective_date,
            "promulgation_date": promulgation_date,
            "promulgation_no": promulgation_no,
        }
    )

    upsert_sql = text(
        """
        INSERT INTO saved_regulations (
            source, category, doc_key, mst, title,
            effective_date, promulgation_date, promulgation_no,
            promulgation_info, source_url, full_text, user_memo,
            saved_at, last_checked_at, update_needed, latest_notice
        )
        VALUES (
            :source, :category, :doc_key, :mst, :title,
            :effective_date, :promulgation_date, :promulgation_no,
            :promulgation_info, :source_url, :full_text, :user_memo,
            NOW(), NOW(), FALSE, ''
        )
        ON CONFLICT (doc_key) DO UPDATE SET
            source = EXCLUDED.source,
            category = EXCLUDED.category,
            mst = CASE WHEN EXCLUDED.mst <> '' THEN EXCLUDED.mst ELSE saved_regulations.mst END,
            title = EXCLUDED.title,
            effective_date = CASE WHEN EXCLUDED.effective_date <> '' THEN EXCLUDED.effective_date ELSE saved_regulations.effective_date END,
            promulgation_date = CASE WHEN EXCLUDED.promulgation_date <> '' THEN EXCLUDED.promulgation_date ELSE saved_regulations.promulgation_date END,
            promulgation_no = CASE WHEN EXCLUDED.promulgation_no <> '' THEN EXCLUDED.promulgation_no ELSE saved_regulations.promulgation_no END,
            promulgation_info = EXCLUDED.promulgation_info,
            source_url = EXCLUDED.source_url,
            full_text = EXCLUDED.full_text,
            user_memo = CASE
                WHEN EXCLUDED.user_memo <> '' THEN EXCLUDED.user_memo
                ELSE saved_regulations.user_memo
            END,
            saved_at = NOW(),
            last_checked_at = NOW(),
            update_needed = FALSE,
            latest_notice = ''
        RETURNING id;
        """
    )
    with engine.begin() as conn:
        result = conn.execute(
            upsert_sql,
            {
                "source": (source or "").strip(),
                "category": (category or "").strip(),
                "doc_key": doc_key.strip(),
                "mst": inferred_mst,
                "title": title.strip(),
                "effective_date": inferred_eff,
                "promulgation_date": inferred_prom,
                "promulgation_no": inferred_no,
                "promulgation_info": (promulgation_info or "").strip(),
                "source_url": (source_url or "").strip(),
                "full_text": safe_text,
                "user_memo": safe_memo,
            },
        )
        saved_id = int(result.scalar_one())
    return saved_id, len(safe_text)


def fetch_saved_regulations(
    category_filter: str = "전체",
    search_keyword: str = "",
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """
    Neon DB의 saved_regulations(신법 DB) 테이블에서 저장된 원문 목록을 구분·키워드로 조회합니다.
    """
    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    where_clauses: List[str] = []
    params: Dict[str, Any] = {"limit": max(limit, 200) if category_filter in ("법", "시행령", "시행규칙", "고시") else limit}

    if category_filter == "법령":
        where_clauses.append(
            "((category ILIKE '%법%' OR category ILIKE '%령%' OR category ILIKE '%규칙%' OR source = '국가법령정보센터') "
            "AND COALESCE(category, '') NOT ILIKE '%행정규칙%' "
            "AND COALESCE(category, '') NOT ILIKE '%고시%' "
            "AND COALESCE(category, '') NOT ILIKE '%훈령%' "
            "AND COALESCE(category, '') NOT ILIKE '%예규%' "
            "AND COALESCE(category, '') NOT ILIKE '%KOSHA%' "
            "AND COALESCE(source, '') NOT ILIKE '%KOSHA%')"
        )
    elif category_filter == "고시·행정규칙":
        where_clauses.append(
            "(category ILIKE '%고시%' OR category ILIKE '%훈령%' OR category ILIKE '%예규%' "
            "OR category ILIKE '%행정규칙%' OR source ILIKE '%행정규칙%')"
        )
    elif category_filter == "KOSHA GUIDE":
        where_clauses.append(
            "(category ILIKE '%KOSHA%' OR category ILIKE '%기술지침%' OR source ILIKE '%KOSHA%')"
        )

    if search_keyword.strip():
        where_clauses.append(
            "(title ILIKE :kw OR COALESCE(user_memo, '') ILIKE :kw "
            "OR COALESCE(full_text, '') ILIKE :kw OR COALESCE(promulgation_info, '') ILIKE :kw "
            "OR COALESCE(latest_notice, '') ILIKE :kw)"
        )
        params["kw"] = f"%{search_keyword.strip()}%"

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    query_sql = text(
        f"""
        SELECT id, source, category, doc_key, COALESCE(mst, '') AS mst, title,
               COALESCE(effective_date, '') AS effective_date,
               COALESCE(promulgation_date, '') AS promulgation_date,
               COALESCE(promulgation_no, '') AS promulgation_no,
               promulgation_info, source_url, full_text, user_memo, saved_at,
               last_checked_at, COALESCE(update_needed, FALSE) AS update_needed,
               COALESCE(latest_notice, '') AS latest_notice
        FROM saved_regulations
        {where_sql}
        ORDER BY COALESCE(update_needed, FALSE) DESC, saved_at DESC, id DESC
        LIMIT :limit;
        """
    )
    with engine.connect() as conn:
        rows = [dict(row) for row in conn.execute(query_sql, params).mappings().all()]

    if category_filter in ("법", "시행령", "시행규칙", "고시"):
        rows = [r for r in rows if classify_regulation_group(r) == category_filter][:limit]

    return rows


def upsert_previous_regulation(
    source: str,
    category: str,
    doc_key: str,
    title: str,
    promulgation_info: str,
    source_url: str,
    full_text: str,
    user_memo: str = "",
    mst: str = "",
    effective_date: str = "",
    promulgation_date: str = "",
    promulgation_no: str = "",
    archived_reason: str = "구법 직접 저장",
) -> Tuple[int, int]:
    """
    구법(연혁/이전 차수) 원문 전체와 메타데이터를 Neon DB의 previous_regulations(구법 DB)에 저장(UPSERT)합니다.
    동일 차수(version_key)는 ON CONFLICT로 안전하게 덮어쓰며, 서로 다른 구법 차수는 모두 보존됩니다.
    """
    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    safe_text = full_text or ""
    safe_memo = (user_memo or "").strip()

    inferred_mst, inferred_eff, inferred_prom, inferred_no = extract_reg_meta_fields(
        {
            "doc_key": doc_key,
            "source_url": source_url,
            "promulgation_info": promulgation_info,
            "full_text": safe_text,
            "mst": mst,
            "effective_date": effective_date,
            "promulgation_date": promulgation_date,
            "promulgation_no": promulgation_no,
        }
    )
    version_key = build_previous_version_key(
        doc_key=doc_key,
        title=title,
        mst=inferred_mst,
        effective_date=inferred_eff,
        promulgation_no=inferred_no,
    )

    upsert_sql = text(
        """
        INSERT INTO previous_regulations (
            source, category, doc_key, mst, version_key, title,
            effective_date, promulgation_date, promulgation_no,
            promulgation_info, source_url, full_text, user_memo, archived_reason, saved_at
        )
        VALUES (
            :source, :category, :doc_key, :mst, :version_key, :title,
            :effective_date, :promulgation_date, :promulgation_no,
            :promulgation_info, :source_url, :full_text, :user_memo, :archived_reason, NOW()
        )
        ON CONFLICT (version_key) DO UPDATE SET
            source = EXCLUDED.source,
            category = EXCLUDED.category,
            doc_key = CASE WHEN EXCLUDED.doc_key <> '' THEN EXCLUDED.doc_key ELSE previous_regulations.doc_key END,
            mst = CASE WHEN EXCLUDED.mst <> '' THEN EXCLUDED.mst ELSE previous_regulations.mst END,
            title = EXCLUDED.title,
            effective_date = CASE WHEN EXCLUDED.effective_date <> '' THEN EXCLUDED.effective_date ELSE previous_regulations.effective_date END,
            promulgation_date = CASE WHEN EXCLUDED.promulgation_date <> '' THEN EXCLUDED.promulgation_date ELSE previous_regulations.promulgation_date END,
            promulgation_no = CASE WHEN EXCLUDED.promulgation_no <> '' THEN EXCLUDED.promulgation_no ELSE previous_regulations.promulgation_no END,
            promulgation_info = EXCLUDED.promulgation_info,
            source_url = EXCLUDED.source_url,
            full_text = EXCLUDED.full_text,
            user_memo = CASE
                WHEN EXCLUDED.user_memo <> '' THEN EXCLUDED.user_memo
                ELSE previous_regulations.user_memo
            END,
            archived_reason = EXCLUDED.archived_reason,
            saved_at = NOW()
        RETURNING id;
        """
    )
    with engine.begin() as conn:
        result = conn.execute(
            upsert_sql,
            {
                "source": (source or "").strip(),
                "category": (category or "").strip(),
                "doc_key": (doc_key or "").strip(),
                "mst": inferred_mst,
                "version_key": version_key,
                "title": title.strip(),
                "effective_date": inferred_eff,
                "promulgation_date": inferred_prom,
                "promulgation_no": inferred_no,
                "promulgation_info": (promulgation_info or "").strip(),
                "source_url": (source_url or "").strip(),
                "full_text": safe_text,
                "user_memo": safe_memo,
                "archived_reason": (archived_reason or "구법 저장").strip(),
            },
        )
        prev_id = int(result.scalar_one())
    return prev_id, len(safe_text)


def archive_current_regulation_to_previous_db(
    reg: Dict[str, Any],
    reason: str = "개정 업데이트 자동 이관",
) -> Tuple[int, int]:
    """
    신법 DB(saved_regulations)에 저장되어 있던 기존 원문과 메타데이터를
    구법 DB(previous_regulations)로 안전하게 이관 저장합니다.
    """
    mst, eff_d, prom_d, prom_no = extract_reg_meta_fields(reg)
    return upsert_previous_regulation(
        source=str(reg.get("source") or "국가법령정보센터"),
        category=str(reg.get("category") or ""),
        doc_key=str(reg.get("doc_key") or ""),
        title=str(reg.get("title") or ""),
        promulgation_info=str(reg.get("promulgation_info") or ""),
        source_url=str(reg.get("source_url") or ""),
        full_text=str(reg.get("full_text") or ""),
        user_memo=str(reg.get("user_memo") or ""),
        mst=mst,
        effective_date=eff_d,
        promulgation_date=prom_d,
        promulgation_no=prom_no,
        archived_reason=reason,
    )


def fetch_previous_regulations(
    category_filter: str = "전체",
    search_keyword: str = "",
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """Neon DB의 previous_regulations(구법 DB)에서 저장·이관된 구법 원문 목록을 조회합니다."""
    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    where_clauses: List[str] = []
    params: Dict[str, Any] = {"limit": max(limit, 200) if category_filter in ("법", "시행령", "시행규칙", "고시") else limit}

    if category_filter == "법령":
        where_clauses.append(
            "((category ILIKE '%법%' OR category ILIKE '%령%' OR category ILIKE '%규칙%' OR source ILIKE '%법령%') "
            "AND COALESCE(category, '') NOT ILIKE '%행정규칙%' "
            "AND COALESCE(category, '') NOT ILIKE '%고시%' "
            "AND COALESCE(category, '') NOT ILIKE '%훈령%' "
            "AND COALESCE(category, '') NOT ILIKE '%예규%' "
            "AND COALESCE(category, '') NOT ILIKE '%KOSHA%')"
        )
    elif category_filter == "고시·행정규칙":
        where_clauses.append(
            "(category ILIKE '%고시%' OR category ILIKE '%훈령%' OR category ILIKE '%예규%' "
            "OR category ILIKE '%행정규칙%' OR source ILIKE '%행정규칙%')"
        )
    elif category_filter == "KOSHA GUIDE":
        where_clauses.append(
            "(category ILIKE '%KOSHA%' OR category ILIKE '%기술지침%' OR source ILIKE '%KOSHA%')"
        )

    if search_keyword.strip():
        where_clauses.append(
            "(title ILIKE :kw OR COALESCE(user_memo, '') ILIKE :kw "
            "OR COALESCE(full_text, '') ILIKE :kw OR COALESCE(promulgation_info, '') ILIKE :kw "
            "OR COALESCE(archived_reason, '') ILIKE :kw)"
        )
        params["kw"] = f"%{search_keyword.strip()}%"

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    query_sql = text(
        f"""
        SELECT id, source, category, doc_key, COALESCE(mst, '') AS mst, version_key, title,
               COALESCE(effective_date, '') AS effective_date,
               COALESCE(promulgation_date, '') AS promulgation_date,
               COALESCE(promulgation_no, '') AS promulgation_no,
               promulgation_info, source_url, full_text, user_memo,
               COALESCE(archived_reason, '') AS archived_reason, saved_at
        FROM previous_regulations
        {where_sql}
        ORDER BY COALESCE(effective_date, '') DESC, saved_at DESC, id DESC
        LIMIT :limit;
        """
    )
    with engine.connect() as conn:
        rows = [dict(row) for row in conn.execute(query_sql, params).mappings().all()]

    if category_filter in ("법", "시행령", "시행규칙", "고시"):
        rows = [r for r in rows if classify_regulation_group(r) == category_filter][:limit]
    return rows


def fetch_previous_regulations_for_law(title: str, doc_key: str = "") -> List[Dict[str, Any]]:
    """
    구법 DB(previous_regulations)에서 특정 법령·고시(동일 doc_key 또는 공백 제거 동일 법령명)의
    저장·이관된 구법 차수 목록을 최신 구법순으로 조회합니다.
    """
    clean_title = (title or "").strip()
    clean_key = (doc_key or "").strip()
    if not clean_title and not clean_key:
        return []

    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    norm_title = re.sub(r"\s+", "", clean_title)
    query_sql = text(
        """
        SELECT id, source, category, doc_key, COALESCE(mst, '') AS mst, version_key, title,
               COALESCE(effective_date, '') AS effective_date,
               COALESCE(promulgation_date, '') AS promulgation_date,
               COALESCE(promulgation_no, '') AS promulgation_no,
               promulgation_info, source_url, full_text, user_memo,
               COALESCE(archived_reason, '') AS archived_reason, saved_at
        FROM previous_regulations
        WHERE (:doc_key <> '' AND doc_key = :doc_key)
           OR REPLACE(title, ' ', '') = :norm_title
        ORDER BY COALESCE(effective_date, '') DESC, COALESCE(promulgation_date, '') DESC, saved_at DESC, id DESC;
        """
    )
    with engine.connect() as conn:
        rows = [
            dict(row)
            for row in conn.execute(
                query_sql,
                {"doc_key": clean_key, "norm_title": norm_title},
            ).mappings().all()
        ]
    return rows


def update_previous_regulation_memo(prev_id: int, new_memo: str) -> None:
    """구법 DB 원문의 개인 메모/태그를 수정합니다."""
    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE previous_regulations SET user_memo = :memo WHERE id = :id"),
            {"memo": (new_memo or "").strip(), "id": prev_id},
        )


def delete_previous_regulation(prev_id: int) -> None:
    """구법 DB 원문 1건을 Neon DB에서 삭제합니다."""
    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM previous_regulations WHERE id = :id"), {"id": prev_id})


def mark_regulation_check_result(reg_id: int, update_needed: bool, latest_notice: str = "") -> None:
    """법령·규정 개정 여부 점검 결과(last_checked_at, update_needed, latest_notice)를 Neon DB에 기록합니다."""
    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE saved_regulations
                SET last_checked_at = NOW(),
                    update_needed = :update_needed,
                    latest_notice = :latest_notice
                WHERE id = :id;
                """
            ),
            {
                "id": reg_id,
                "update_needed": bool(update_needed),
                "latest_notice": (latest_notice or "").strip(),
            },
        )


def update_saved_regulation_memo(reg_id: int, new_memo: str) -> None:
    """저장된 원문의 개인 메모/태그를 수정합니다."""
    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE saved_regulations SET user_memo = :memo WHERE id = :id"),
            {"memo": (new_memo or "").strip(), "id": reg_id},
        )


def delete_saved_regulation(reg_id: int) -> None:
    """저장된 원문 1건을 Neon DB에서 삭제합니다."""
    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM saved_regulations WHERE id = :id"), {"id": reg_id})


def fetch_cached_amendment_analysis(doc_key: str) -> Optional[Dict[str, Any]]:
    """
    Neon DB의 regulation_amendment_analyses 테이블에서 특정 doc_key의
    캐시된 개정내용 분석 및 신·구법 대비표를 조회합니다.
    """
    clean_key = (doc_key or "").strip()
    if not clean_key:
        return None
    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    query_sql = text(
        """
        SELECT id, doc_key, title, comparison_sig, old_version_label,
               new_version_label, comparison_json, analysis_markdown,
               model_name, updated_at
        FROM regulation_amendment_analyses
        WHERE doc_key = :doc_key
        LIMIT 1;
        """
    )
    with engine.connect() as conn:
        row = conn.execute(query_sql, {"doc_key": clean_key}).mappings().first()
    if not row:
        return None

    record = dict(row)
    try:
        parsed_rows = json.loads(record.get("comparison_json") or "[]")
        record["comparison_rows"] = parsed_rows if isinstance(parsed_rows, list) else []
    except Exception:
        record["comparison_rows"] = []
    return record


def fetch_cached_amendment_analyses_map(doc_keys: List[str]) -> Dict[str, Dict[str, Any]]:
    """
    여러 법령·고시의 doc_key 목록에 대해 Neon DB에 캐시된 개정 전후 비교표 및 분석 결과를
    단 1회의 쿼리로 일괄 조회하여 {doc_key: record} 딕셔너리로 반환합니다.
    """
    clean_keys = list(dict.fromkeys([str(k or "").strip() for k in doc_keys if str(k or "").strip()]))
    if not clean_keys:
        return {}
    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    query_sql = text(
        """
        SELECT id, doc_key, title, comparison_sig, old_version_label,
               new_version_label, comparison_json, analysis_markdown,
               model_name, updated_at
        FROM regulation_amendment_analyses
        WHERE doc_key = ANY(:doc_keys);
        """
    )
    out: Dict[str, Dict[str, Any]] = {}
    with engine.connect() as conn:
        rows = conn.execute(query_sql, {"doc_keys": clean_keys}).mappings().all()
    for row in rows:
        rec = dict(row)
        try:
            parsed_rows = json.loads(rec.get("comparison_json") or "[]")
            rec["comparison_rows"] = parsed_rows if isinstance(parsed_rows, list) else []
        except Exception:
            rec["comparison_rows"] = []
        out[str(rec.get("doc_key") or "").strip()] = rec
    return out


def upsert_amendment_analysis(
    doc_key: str,
    title: str,
    comparison_sig: str,
    old_version_label: str,
    new_version_label: str,
    comparison_rows: List[Dict[str, str]],
    analysis_markdown: str,
    model_name: str,
) -> int:
    """
    생성된 신·구법 대비표와 Gemini 개정내용 분석 결과를 Neon DB에 캐시 저장(UPSERT)하여
    동일 항목 재선택 시 AI 중복 호출을 방지합니다.
    """
    engine = get_neon_engine(get_secret("NEON_DATABASE_URL"))
    comp_json = json.dumps(comparison_rows, ensure_ascii=False)
    upsert_sql = text(
        """
        INSERT INTO regulation_amendment_analyses (
            doc_key, title, comparison_sig, old_version_label, new_version_label,
            comparison_json, analysis_markdown, model_name, updated_at
        )
        VALUES (
            :doc_key, :title, :comparison_sig, :old_version_label, :new_version_label,
            :comparison_json, :analysis_markdown, :model_name, NOW()
        )
        ON CONFLICT (doc_key) DO UPDATE SET
            title = EXCLUDED.title,
            comparison_sig = EXCLUDED.comparison_sig,
            old_version_label = EXCLUDED.old_version_label,
            new_version_label = EXCLUDED.new_version_label,
            comparison_json = EXCLUDED.comparison_json,
            analysis_markdown = EXCLUDED.analysis_markdown,
            model_name = EXCLUDED.model_name,
            updated_at = NOW()
        RETURNING id;
        """
    )
    with engine.begin() as conn:
        res = conn.execute(
            upsert_sql,
            {
                "doc_key": doc_key.strip(),
                "title": title.strip(),
                "comparison_sig": comparison_sig.strip(),
                "old_version_label": (old_version_label or "").strip(),
                "new_version_label": (new_version_label or "").strip(),
                "comparison_json": comp_json,
                "analysis_markdown": (analysis_markdown or "").strip(),
                "model_name": (model_name or "").strip(),
            },
        )
        return int(res.scalar_one())


# ------------------------------------------------------------------------------
# [블록 6] 공공 API 공통 통신 및 JSON/XML 안전 파싱 도우미 (+ 민감 키 마스킹)
# 비유: 관공서 서버에 서류를 요청했을 때 JSON이나 XML 중 어떤 봉투로 오든
#       찢어지지 않게 안전하게 개봉하고, 오류가 나더라도 내 비밀 API 키는
#       절대 화면에 노출되지 않게 검은펜(***)으로 가려주는 보안 요원입니다.
# ------------------------------------------------------------------------------
def mask_sensitive_text(raw_text: Any) -> str:
    """
    에러 메시지나 URL에 포함된 serviceKey, OC, API 키 원문을 '***'로 마스킹합니다.
    """
    masked = str(raw_text or "")
    # 1) URL 쿼리 파라미터 형태 마스킹 (serviceKey=..., OC=..., apiKey=..., key=...)
    masked = re.sub(
        r"(?i)([?&](?:serviceKey|oc|apiKey|key|password|token)=)([^&\s'\"<>]+)",
        r"\1***",
        masked,
    )
    # 2) secrets.toml에 등록된 실제 키 원문(인코딩/디코딩 버전 모두) 직접 치환
    for secret_key in ("DATA_GO_KR_API_KEY", "LAW_API_OC", "GEMINI_API_KEY", "APP_PASSWORD"):
        val = get_secret(secret_key)
        if val and len(val) >= 4 and "여기에_" not in val:
            for variant in {val, unquote(val), quote(val, safe="")}:
                if variant and len(variant) >= 4:
                    masked = masked.replace(variant, "***")
    return masked


def clean_request_params(params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """값이 비어 있거나(None, 빈 문자열) 공백뿐인 파라미터는 요청에서 제외합니다."""
    if not params:
        return {}
    cleaned: Dict[str, Any] = {}
    for k, v in params.items():
        if v is None:
            continue
        if isinstance(v, str) and not v.strip():
            continue
        cleaned[k] = v
    return cleaned


def mask_params_dict(params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """디버그 표시용 파라미터 딕셔너리에서 serviceKey, OC 등 민감 값을 '***'로 마스킹합니다."""
    if not params:
        return {}
    sensitive_keys = {"servicekey", "oc", "apikey", "key", "password", "token"}
    masked: Dict[str, Any] = {}
    for k, v in params.items():
        if str(k).lower() in sensitive_keys:
            masked[k] = "***"
        else:
            masked[k] = mask_sensitive_text(v)
    return masked


def build_debug_record(
    api_name: str,
    url: str,
    params: Optional[Dict[str, Any]],
    status_code: Optional[int],
    response_text: str,
    note: str = "",
) -> Dict[str, Any]:
    """API 호출 디버그 정보(마스킹된 요청 URL·파라미터, HTTP 상태코드, 응답 원문 500자)를 생성합니다."""
    return {
        "api_name": api_name,
        "url": mask_sensitive_text(url),
        "params": mask_params_dict(params),
        "status_code": status_code,
        "response_preview": mask_sensitive_text((response_text or "")[:500]),
        "note": mask_sensitive_text(note),
    }


BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


def _build_request_headers(url: str, custom_headers: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """요청 대상 URL에 맞는 기본 HTTP 헤더를 구성합니다. (law.go.kr 호출 시 브라우저 User-Agent + Referer 자동 적용)"""
    req_headers: Dict[str, str] = {
        "User-Agent": BROWSER_USER_AGENT,
        "Accept": "application/json, application/xml, text/xml, */*;q=0.8",
        "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
    }
    if "law.go.kr" in (url or "").lower():
        req_headers["Referer"] = "https://open.law.go.kr/"
    if custom_headers:
        req_headers.update(custom_headers)
    return req_headers


def http_get_with_retry(
    url: str,
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: Tuple[int, int] = (5, 15),
    max_retries: int = 2,
) -> requests.Response:
    """공공 API 호출 시 일시적인 네트워크 끊김이나 5xx 서버 오류에 대비해 재시도하며, 오류 시 키를 마스킹합니다."""
    default_headers = _build_request_headers(url, headers)
    clean_params = clean_request_params(params)

    last_err: Optional[Exception] = None
    for attempt in range(max_retries + 1):
        try:
            resp = requests.get(url, params=clean_params, headers=default_headers, timeout=timeout)
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < max_retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            resp.raise_for_status()
            return resp
        except requests.RequestException as err:
            last_err = err
            if attempt < max_retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise RuntimeError(mask_sensitive_text(str(err))) from None
    raise RuntimeError(f"HTTP 요청 실패: {mask_sensitive_text(str(last_err))}")


def http_get_safe_with_debug(
    url: str,
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: Tuple[int, int] = (5, 15),
    max_retries: int = 2,
) -> Tuple[Optional[requests.Response], Optional[int], str, Optional[str], str]:
    """
    HTTP 4xx/5xx 응답이 오더라도 상태 코드와 실제 응답 원문(앞 500자 확인용)을 잃지 않고 돌려줍니다.
    반환값: (Response 객체 또는 None, HTTP 상태코드, 실제 응답 텍스트, 마스킹된 오류 메시지, 마스킹된 최종 요청 URL)
    """
    default_headers = _build_request_headers(url, headers)
    clean_params = clean_request_params(params)

    last_resp: Optional[requests.Response] = None
    last_err: Optional[Exception] = None
    for attempt in range(max_retries + 1):
        try:
            resp = requests.get(url, params=clean_params, headers=default_headers, timeout=timeout)
            last_resp = resp
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < max_retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            final_url = mask_sensitive_text(resp.url)
            if resp.status_code >= 400:
                return (
                    resp,
                    resp.status_code,
                    resp.text or "",
                    f"HTTP {resp.status_code} 오류 ({final_url})",
                    final_url,
                )
            return resp, resp.status_code, resp.text or "", None, final_url
        except requests.RequestException as err:
            last_err = err
            if attempt < max_retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            status_code = last_resp.status_code if last_resp is not None else None
            raw_text = (last_resp.text or "") if last_resp is not None else ""
            final_url = mask_sensitive_text(last_resp.url if last_resp is not None else url)
            return None, status_code, raw_text, mask_sensitive_text(str(err)), final_url
    return None, None, "", mask_sensitive_text(str(last_err)), mask_sensitive_text(url)


def xml_element_to_dict(elem: ET.Element) -> Any:
    """XML 트리 구조를 파이썬 딕셔너리(dict)로 재귀 변환하는 번역기입니다."""
    children = list(elem)
    if not children:
        return (elem.text or "").strip()

    result: Dict[str, Any] = {}
    for child in children:
        tag = child.tag.split("}")[-1]  # 네임스페이스 제거
        child_val = xml_element_to_dict(child)
        if tag in result:
            if not isinstance(result[tag], list):
                result[tag] = [result[tag]]
            result[tag].append(child_val)
        else:
            result[tag] = child_val
    return result


def safe_parse_json_or_xml(resp: requests.Response) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    공공 API 응답을 JSON → XML 순서로 안전하게 파싱합니다.
    HTML 안내 페이지(미승인, IP 차단, OC 오류, script 경고창 등)가 내려온 경우
    조용히 넘어가지 않고 원인을 추출해 명확한 오류 메시지로 반환합니다.
    """
    raw_text = (resp.text or "").strip()
    if not raw_text:
        return None, "API가 빈 응답을 반환했습니다."

    # 1) HTML/JavaScript 안내·오류 페이지 조기 감지 (미승인, IP 차단, OC 오류 등)
    lower_head = raw_text[:600].lower()
    html_markers = ("<html", "<!doctype html", "<script", "<body", "<head", "<title")
    if any(marker in lower_head for marker in html_markers):
        readable = re.sub(r"\s+", " ", BeautifulSoup(raw_text, "html.parser").get_text(" ", strip=True)).strip()
        hint = f" — 안내 문구: {readable[:180]}" if readable else ""
        return None, mask_sensitive_text(
            f"API가 JSON/XML 대신 HTML/안내 페이지를 반환했습니다(미승인·OC 오류·IP 차단 여부 확인 필요){hint}"
        )

    # 2) JSON 파싱 시도
    if raw_text.startswith("{") or raw_text.startswith("["):
        try:
            parsed = resp.json()
            if isinstance(parsed, dict):
                return parsed, None
            return {"data": parsed}, None
        except ValueError as json_err:
            return None, f"JSON 파싱 오류: {json_err}"

    # 3) XML 파싱 시도
    try:
        root = ET.fromstring(raw_text.encode("utf-8"))
        parsed_xml = {root.tag.split("}")[-1]: xml_element_to_dict(root)}

        # 공공데이터포털 표준 인증 오류(<OpenAPI_ServiceResponse>) 감지
        if "OpenAPI_ServiceResponse" in parsed_xml:
            header = parsed_xml["OpenAPI_ServiceResponse"].get("cmmMsgHeader", {})
            reason_code = header.get("returnReasonCode") or ""
            err_msg = header.get("returnAuthMsg") or header.get("errMsg") or "공공데이터포털 인증 오류"
            code_part = f"(코드 {reason_code}) " if reason_code else ""
            return None, mask_sensitive_text(f"공공데이터포털 API 오류 {code_part}: {err_msg}")

        return parsed_xml, None
    except ET.ParseError as xml_err:
        return None, f"XML/JSON 파싱 실패 (예상치 못한 텍스트 응답): {xml_err}"


def ensure_list(val: Any) -> List[Any]:
    """API 결과가 1건이면 dict, 여러 건이면 list로 오는 불규칙한 구조를 항상 list로 통일합니다."""
    if val is None or val == "":
        return []
    if isinstance(val, list):
        return val
    return [val]


def extract_keywords_from_inputs(chemical_name: str, process_overview: str) -> List[str]:
    """사용자 입력값에서 법령 조항 필터링에 쓸 핵심 단어를 추출합니다."""
    base_safety_terms = [
        "인허가", "허가", "신고", "설비", "기준", "규정량", "노출기준",
        "공정안전", "유해화학물질", "위험물", "방폭", "국소배기", "저장", "취급",
    ]
    raw_tokens = re.findall(r"[가-힣A-Za-z0-9-]{2,}", f"{chemical_name} {process_overview}")
    # 너무 흔한 조사/단어 제외 후 상위 키워드 결합
    unique_tokens = []
    for tok in raw_tokens:
        if tok not in unique_tokens and len(tok) >= 2:
            unique_tokens.append(tok)
    return unique_tokens[:15] + base_safety_terms


def is_revised_within_years(date_str: str, years: int = 3) -> bool:
    """YYYYMMDD 형식의 시행일자가 최근 N년 이내인지 판별합니다."""
    digits = re.sub(r"\D", "", str(date_str or ""))
    if len(digits) != 8:
        return False
    try:
        target_dt = datetime.strptime(digits, "%Y%m%d").date()
        cutoff = datetime.now(KST).date() - timedelta(days=365 * years)
        return target_dt >= cutoff
    except ValueError:
        return False


def format_yyyymmdd(date_str: str) -> str:
    """20240517 -> 2024-05-17 형태로 읽기 좋게 바꿉니다."""
    digits = re.sub(r"\D", "", str(date_str or ""))
    if len(digits) == 8:
        return f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}"
    return str(date_str or "확인불가")


# ------------------------------------------------------------------------------
# [블록 7] 1단계 모듈: 국가법령정보센터 Open API 법령 검색 모듈
# 비유: 3대 화공안전 법령(산안법·화관법·위험물안전관리법)의 법→시행령→시행규칙→고시와
#       최근 3년 개정 원문을 국가법령정보센터에서 직접 팩스로 받아오는 '법령 조사관'입니다.
# ------------------------------------------------------------------------------
LAW_SEARCH_URL = "https://www.law.go.kr/DRF/lawSearch.do"
LAW_SERVICE_URL = "https://www.law.go.kr/DRF/lawService.do"
ADMRUL_SERVICE_URL = "https://www.law.go.kr/DRF/admrulService.do"


def _extract_relevant_articles_from_law_detail(
    law_detail: Dict[str, Any],
    keywords: List[str],
    max_articles: int = 8,
    max_chars_per_article: int = 650,
) -> Tuple[str, str]:
    """
    법령 본문(JSON/XML 변환 결과)에서 제개정 이유와 현장 조건과 관련 높은 핵심 조문을 원문 그대로 발췌합니다.
    """
    # JSON은 최상위가 {"법령": {...}}, XML 변환도 {"법령": {...}} 구조가 일반적입니다.
    law_body = law_detail.get("법령", law_detail)
    if not isinstance(law_body, dict):
        return "", ""

    # 1) 개정이유 원문 추출 (최근 3년 개정 분석의 1차 근거)
    revision_reason = ""
    reason_node = law_body.get("개정이유")
    if isinstance(reason_node, dict):
        revision_reason = str(reason_node.get("개정이유내용", "")).strip()
    elif isinstance(reason_node, str):
        revision_reason = reason_node.strip()
    if len(revision_reason) > 900:
        revision_reason = revision_reason[:900] + "... (이하 생략)"

    # 2) 조문 단위 원문 추출
    jomun_section = law_body.get("조문", {})
    jomun_units = ensure_list(jomun_section.get("조문단위") if isinstance(jomun_section, dict) else None)

    scored_articles: List[Tuple[int, str]] = []
    for unit in jomun_units:
        if not isinstance(unit, dict):
            continue
        art_no = str(unit.get("조문번호", "")).strip()
        art_title = str(unit.get("조문제목", "")).strip()
        art_content = str(unit.get("조문내용", "")).strip()

        # 항/호 내용도 함께 평탄화
        hang_texts = []
        for hang in ensure_list(unit.get("항")):
            if isinstance(hang, dict):
                h_txt = str(hang.get("항내용", "")).strip()
                if h_txt:
                    hang_texts.append(h_txt)
                for ho in ensure_list(hang.get("호")):
                    if isinstance(ho, dict) and ho.get("호내용"):
                        hang_texts.append(str(ho.get("호내용")).strip())
            elif isinstance(hang, str):
                hang_texts.append(hang.strip())

        full_text = " ".join([t for t in [art_content] + hang_texts if t])
        if not full_text:
            continue

        # 입력 키워드와 겹치는 개수로 관련도 점수 계산
        score = sum(1 for kw in keywords if kw.lower() in full_text.lower() or kw.lower() in art_title.lower())
        if score > 0:
            snippet = full_text[:max_chars_per_article] + ("..." if len(full_text) > max_chars_per_article else "")
            formatted = f"- 제{art_no}조({art_title}): {snippet}"
            scored_articles.append((score, formatted))

    scored_articles.sort(key=lambda x: x[0], reverse=True)
    selected_text = "\n".join([item[1] for item in scored_articles[:max_articles]])
    return revision_reason, selected_text


def _fetch_old_and_new_snippet(oc_code: str, law_name: str) -> str:
    """
    국가법령정보센터 '신구법 비교(target=oldAndNew)' API를 조회해
    구법 vs 신법 변경 원문이 있으면 발췌합니다.
    """
    try:
        search_resp = http_get_with_retry(
            LAW_SEARCH_URL,
            params={"OC": oc_code, "target": "oldAndNew", "type": "JSON", "query": law_name, "display": 3},
        )
        parsed, err = safe_parse_json_or_xml(search_resp)
        if err or not parsed:
            return ""

        root = parsed.get("OldAndNewSearch", parsed)
        items = ensure_list(root.get("oldAndNew") if isinstance(root, dict) else None)
        if not items:
            return ""

        # 법령명이 정확히 일치하는 최신 신구법 비교 1건 선택
        matched = None
        for item in items:
            if isinstance(item, dict) and str(item.get("법령명한글", "")).strip() == law_name:
                matched = item
                break
        if not matched:
            matched = items[0] if isinstance(items[0], dict) else None
        if not matched:
            return ""

        mst = matched.get("신구법일련번호") or matched.get("법령일련번호")
        if not mst:
            return ""

        detail_resp = http_get_with_retry(
            LAW_SERVICE_URL,
            params={"OC": oc_code, "target": "oldAndNew", "MST": mst, "type": "JSON"},
        )
        detail_parsed, detail_err = safe_parse_json_or_xml(detail_resp)
        if detail_err or not detail_parsed:
            return ""

        # 신구법 비교 원문 중 핵심 1,200자 발췌
        raw_summary = str(detail_parsed)
        raw_summary = re.sub(r"\s+", " ", raw_summary)
        return raw_summary[:1200] + ("..." if len(raw_summary) > 1200 else "")
    except Exception:
        return ""


def module1_search_public_laws(
    chemical_name: str,
    process_overview: str,
    progress_callback=None,
) -> Tuple[str, List[str]]:
    """
    [1단계 모듈] 국가법령정보센터 Open API를 호출하여
    산업안전보건법, 화학물질관리법, 위험물안전관리법의 수직 계층(법/시행령/시행규칙/고시)
    원문과 최근 3년 이내 개정 정보를 수집합니다.

    반환값: (수집된 공공데이터 원문 텍스트, 수집 상태 로그 리스트)
    """
    oc_code = get_secret("LAW_API_OC")
    logs: List[str] = []

    if not oc_code or "여기에_" in oc_code:
        msg = (
            "[1단계 법령 API 수집 결과]\n"
            "- 상태: 국가법령정보센터 Open API 인증코드(LAW_API_OC)가 설정되지 않았습니다.\n"
            "- 처리 지침: 모든 법령 수치 및 조항은 반드시 [국가법령정보센터 직접 검색 요망]으로 표기하세요."
        )
        logs.append("⚠️ LAW_API_OC 미설정 → 국가법령정보센터 API 호출 생략")
        return msg, logs

    keywords = extract_keywords_from_inputs(chemical_name, process_overview)

    # 3대 법령의 수직 계층 검색 목록 (법률 → 시행령 → 시행규칙)
    target_statutes = [
        ("산업안전보건법", "law"),
        ("산업안전보건법 시행령", "law"),
        ("산업안전보건법 시행규칙", "law"),
        ("산업안전보건기준에 관한 규칙", "law"),
        ("화학물질관리법", "law"),
        ("화학물질관리법 시행령", "law"),
        ("화학물질관리법 시행규칙", "law"),
        ("위험물안전관리법", "law"),
        ("위험물안전관리법 시행령", "law"),
        ("위험물안전관리법 시행규칙", "law"),
        # 주요 관련 고시(행정규칙)
        ("화학물질 및 물리적 인자의 노출기준", "admrul"),
        ("공정안전보고서의 제출", "admrul"),
    ]

    collected_sections: List[str] = ["=== [1단계: 국가법령정보센터 Open API 수집 원문] ==="]
    success_count = 0

    for idx, (query_name, api_target) in enumerate(target_statutes, start=1):
        if progress_callback:
            progress_callback(f"📜 [1/3 단계] 국가법령정보센터 조회 중 ({idx}/{len(target_statutes)}): {query_name}")

        try:
            search_params: Dict[str, Any] = {
                "OC": oc_code,
                "target": api_target,
                "type": "JSON",
                "query": query_name,
                "display": 10,
            }
            search_resp = http_get_with_retry(LAW_SEARCH_URL, params=search_params)
            parsed, parse_err = safe_parse_json_or_xml(search_resp)
            if parse_err or not parsed:
                logs.append(f"⚠️ '{query_name}' 목록 조회 파싱 실패: {parse_err}")
                collected_sections.append(f"\n■ {query_name}: [국가법령정보센터 직접 검색 요망] (사유: {parse_err})")
                continue

            # target='law' -> LawSearch.law / target='admrul' -> AdmRulSearch.admrul
            if api_target == "law":
                root = parsed.get("LawSearch", parsed)
                items = ensure_list(root.get("law") if isinstance(root, dict) else None)
                name_field, id_field = "법령명한글", "법령일련번호"
            else:
                root = parsed.get("AdmRulSearch", parsed)
                items = ensure_list(root.get("admrul") if isinstance(root, dict) else None)
                name_field, id_field = "행정규칙명", "행정규칙일련번호"

            if not items:
                logs.append(f"ℹ️ '{query_name}' 검색 결과 없음")
                collected_sections.append(f"\n■ {query_name}: [국가법령정보센터 직접 검색 요망] (API 검색 결과 0건)")
                continue

            # 현행 법령 중 이름이 가장 정확히 일치하는 1건 선택
            chosen = None
            for item in items:
                if not isinstance(item, dict):
                    continue
                item_name = str(item.get(name_field, "")).strip()
                if item_name == query_name:
                    chosen = item
                    break
            if chosen is None:
                chosen = items[0] if isinstance(items[0], dict) else None
            if chosen is None:
                collected_sections.append(f"\n■ {query_name}: [국가법령정보센터 직접 검색 요망]")
                continue

            exact_name = str(chosen.get(name_field, query_name)).strip()
            mst_id = str(chosen.get(id_field, "")).strip()
            promulgation_dt = format_yyyymmdd(chosen.get("공포일자") or chosen.get("발령일자") or "")
            effective_dt_raw = chosen.get("시행일자") or ""
            effective_dt = format_yyyymmdd(effective_dt_raw)
            rev_type = str(chosen.get("제개정구분명", "확인불가")).strip()
            recent_3yr = "예(최근 3년 이내 시행)" if is_revised_within_years(effective_dt_raw, 3) else "아니오(3년 초과 또는 미확인)"

            section_lines = [
                f"\n■ [{exact_name}] (구분: {'법령' if api_target == 'law' else '행정규칙/고시'})",
                f"- 일련번호: {mst_id or '미확인'} | 제개정구분: {rev_type}",
                f"- 공포/발령일자: {promulgation_dt} | 시행일자: {effective_dt} | 최근 3년 이내 개정 여부: {recent_3yr}",
            ]

            # 법령/행정규칙 상세 본문 API 조회
            if mst_id:
                service_params = {
                    "OC": oc_code,
                    "target": api_target,
                    "type": "JSON",
                }
                if api_target == "law":
                    service_params["MST"] = mst_id
                else:
                    service_params["ID"] = mst_id

                try:
                    detail_resp = http_get_with_retry(LAW_SERVICE_URL, params=service_params)
                    detail_parsed, detail_err = safe_parse_json_or_xml(detail_resp)
                    if not detail_err and detail_parsed:
                        if api_target == "law":
                            rev_reason, articles_txt = _extract_relevant_articles_from_law_detail(
                                detail_parsed, keywords=keywords
                            )
                            if rev_reason:
                                section_lines.append(f"- [개정이유 원문]: {rev_reason}")
                            if articles_txt:
                                section_lines.append(f"- [관련 발췌 조문 원문]:\n{articles_txt}")
                            else:
                                section_lines.append("- [관련 발췌 조문 원문]: 키워드 매칭 조문 없음 → [국가법령정보센터 직접 검색 요망]")
                        else:
                            # 행정규칙(고시) 원문 발췌
                            admrul_body = detail_parsed.get("AdmRulService", detail_parsed)
                            raw_admrul = re.sub(r"\s+", " ", str(admrul_body))
                            section_lines.append(f"- [고시 원문 발췌]: {raw_admrul[:1400]}...")
                    else:
                        section_lines.append(f"- [본문 조회 실패]: {detail_err} → [국가법령정보센터 직접 검색 요망]")
                except Exception as detail_exc:
                    section_lines.append(f"- [본문 조회 오류]: {detail_exc} → [국가법령정보센터 직접 검색 요망]")

            # 법률(3대 모법)이고 최근 3년 이내 개정이라면 신구법 비교 원문 추가 조회
            if api_target == "law" and query_name in ("산업안전보건법", "화학물질관리법", "위험물안전관리법"):
                old_new = _fetch_old_and_new_snippet(oc_code, exact_name)
                if old_new:
                    section_lines.append(f"- [신구법 비교 API 원문 발췌]: {old_new}")

            collected_sections.append("\n".join(section_lines))
            success_count += 1
            logs.append(f"✅ '{exact_name}' 원문 수집 완료 (시행일: {effective_dt})")

        except Exception as exc:
            safe_exc = mask_sensitive_text(exc)
            logs.append(f"❌ '{query_name}' API 통신 오류: {safe_exc}")
            collected_sections.append(f"\n■ {query_name}: [국가법령정보센터 직접 검색 요망] (통신 오류: {safe_exc})")

    if success_count == 0:
        collected_sections.append(
            "\n⚠️ 주의: 국가법령정보센터 Open API에서 수집된 법령 원문이 0건입니다. "
            "모든 법령 항목은 반드시 [국가법령정보센터 직접 검색 요망]으로 기재하세요."
        )

    return "\n".join(collected_sections), logs


# ------------------------------------------------------------------------------
# [블록 8] 2단계 모듈: 공공데이터포털 KOSHA 스마트검색 API + 공개 검색 폴백
# 공식 활용가이드 명세(16. 한국산업안전보건공단_안전보건법령 스마트검색 오픈API활용가이드.docx):
#   - 요청 URL: https://apis.data.go.kr/B552468/srch/smartSearch
#   - 필수 파라미터(5종): serviceKey, pageNo, numOfRows, searchValue, category
#   - category 코드: 0(전체), 1(산안법), 2(시행령), 3(시행규칙), 4(기준규칙),
#                    5(고시·훈령·예규), 6(미디어), 7(KOSHA GUIDE),
#                    8(중대재해처벌법), 9(중대재해처벌법 시행령), 11(취업제한규칙)
# ------------------------------------------------------------------------------
DEFAULT_KOSHA_API_URL = "https://apis.data.go.kr/B552468/srch/smartSearch"
DEFAULT_KOSHA_SEARCH_PARAM = "searchValue"
# 공식 활용가이드(16. 한국산업안전보건공단_안전보건법령 스마트검색 오픈API활용가이드.docx) 기준
# 요청 파라미터명: category / KOSHA GUIDE(안전보건기술지침) 전용 코드값: "7"
KOSHA_GUIDE_CATEGORY_CODE = "7"
# 안전보건공단 신규 산업안전포털 공식 기술지원규정(KOSHA GUIDE) 검색 페이지 (구형 guidanceSearch.do 404 대체)
KOSHA_PORTAL_GUIDE_URL = "https://portal.kosha.or.kr/archive/resources/tech-support/search"

KOSHA_CATEGORY_LABELS: Dict[str, str] = {
    "0": "전체",
    "1": "산업안전보건법",
    "2": "산업안전보건법 시행령",
    "3": "산업안전보건법 시행규칙",
    "4": "산업안전보건기준에 관한 규칙",
    "5": "고시·훈령·예규",
    "6": "안전보건 미디어",
    "7": "KOSHA GUIDE",
    "8": "중대재해처벌법",
    "9": "중대재해처벌법 시행령",
    "11": "유해·위험작업의 취업 제한에 관한 규칙",
}

# 국가법령정보센터 공식 한글 법령주소(/법령/법령명, /법령별표서식/(법령명,별표N))용 공백 제거 법령명 매핑
KOSHA_LAW_SLUG_BY_CODE: Dict[str, str] = {
    "1": "산업안전보건법",
    "2": "산업안전보건법시행령",
    "3": "산업안전보건법시행규칙",
    "4": "산업안전보건기준에관한규칙",
    "8": "중대재해처벌등에관한법률",
    "9": "중대재해처벌등에관한법률시행령",
    "11": "유해·위험작업의취업제한에관한규칙",
}

KOSHA_LAW_SLUG_ALIASES: Dict[str, str] = {
    "산업안전보건법": "산업안전보건법",
    "산업안전보건법시행령": "산업안전보건법시행령",
    "산업안전보건법시행규칙": "산업안전보건법시행규칙",
    "산업안전보건기준에관한규칙": "산업안전보건기준에관한규칙",
    "중대재해처벌법": "중대재해처벌등에관한법률",
    "중대재해처벌등에관한법률": "중대재해처벌등에관한법률",
    "중대재해처벌법시행령": "중대재해처벌등에관한법률시행령",
    "중대재해처벌등에관한법률시행령": "중대재해처벌등에관한법률시행령",
    "유해·위험작업취업제한규칙": "유해·위험작업의취업제한에관한규칙",
    "유해·위험작업의취업제한에관한규칙": "유해·위험작업의취업제한에관한규칙",
}


def resolve_kosha_api_url() -> str:
    """
    secrets.toml의 KOSHA_API_URL을 실제 스마트검색 엔드포인트로 정규화합니다.
    - 미설정 또는 옛 잘못된 주소(koshaGuide/getKoshaGuideList) → DEFAULT_KOSHA_API_URL 사용
    - Base URL(.../B552468/srch)만 적혀 있으면 '/smartSearch' 자동 보정
    """
    raw_url = get_secret("KOSHA_API_URL").rstrip("/")
    if not raw_url or "여기에_" in raw_url or "koshaGuide/getKoshaGuideList" in raw_url:
        return DEFAULT_KOSHA_API_URL
    if raw_url.endswith("/B552468/srch"):
        return f"{raw_url}/smartSearch"
    return raw_url


def _strip_html_tags(text_val: str) -> str:
    """API 응답의 강조 태그(<em class='smart'>, <b> 등)를 제거해 깔끔한 한 줄 텍스트로 정리합니다."""
    if not text_val:
        return ""
    if "<" in text_val and ">" in text_val:
        return re.sub(r"\s+", " ", BeautifulSoup(text_val, "html.parser").get_text(" ", strip=True)).strip()
    return re.sub(r"\s+", " ", text_val).strip()


def _clean_kosha_body_text(text_val: str) -> str:
    """KOSHA 본문 텍스트에서 강조 태그만 제거하고 줄바꿈은 보존해 앱 안에서 읽기 좋게 정리합니다."""
    if not text_val:
        return ""
    cleaned = re.sub(r"(?i)<br\s*/?>", "\n", text_val)
    if "<" in cleaned and ">" in cleaned:
        cleaned = BeautifulSoup(cleaned, "html.parser").get_text("", strip=False)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.splitlines()]
    # 빈 줄이 3줄 이상 연속되지 않게 정리
    compact_lines: List[str] = []
    for ln in lines:
        if not ln:
            if compact_lines and compact_lines[-1] != "":
                compact_lines.append("")
        else:
            compact_lines.append(ln)
    return "\n".join(compact_lines).strip()


def _encode_law_go_kr_url(path: str) -> str:
    """국가법령정보센터 한글 경로를 Streamlit LinkColumn에서 깨지지 않도록 안전하게 URL 인코딩합니다."""
    normalized_path = path if path.startswith("/") else f"/{path}"
    return f"https://www.law.go.kr{quote(normalized_path, safe='/:(),')}"


def _find_direct_web_url_in_entry(entry: Dict[str, Any]) -> str:
    """KOSHA API 응답 항목(dict) 안에 http:// 또는 https://로 시작하는 실제 웹 URL 필드가 있는지 우선 탐색합니다."""
    priority_keys = ("filepath", "url", "link", "detailUrl", "atchFileUrl", "fileUrl", "webUrl")
    for k in priority_keys:
        val = str(entry.get(k) or "").strip()
        if val.startswith("http://") or val.startswith("https://"):
            return val
    # 우선 키에 없다면 나머지 문자열 필드에서도 실제 웹 URL 탐색
    for k, v in entry.items():
        if k in priority_keys:
            continue
        if isinstance(v, str):
            val = v.strip()
            if val.startswith("http://") or val.startswith("https://"):
                return val
    return ""


def _build_kosha_item_link(
    entry: Dict[str, Any],
    raw_cat: str,
    category: str,
    title: str,
    body_text: str,
    real_guide_code: str,
) -> str:
    """
    KOSHA 스마트검색 응답 항목에 대한 정확한 공식 원문 링크를 생성합니다.
    1) 응답 내 http(s):// 실제 URL 우선 사용
    2) 법령 항목 → 국가법령정보센터 공식 한글 주소 (별표·서식 / 조문 / 일반 법령)
    3) 고시·훈령·예규 → 국가법령정보센터 행정규칙 주소
    4) KOSHA GUIDE / 미디어 → 내부코드(KOSHA01_...) 절대 미사용, 실제 지침번호·제목 검색 또는 스마트검색 포털
    """
    # 1) API 응답 내 실제 http(s) URL이 있으면 최우선 사용
    direct_url = _find_direct_web_url_in_entry(entry)
    if direct_url:
        return direct_url

    # 2) 법령 항목 판별 (카테고리 코드 1,2,3,4,8,9,11 또는 법령명 매칭)
    cat_compact = re.sub(r"\s+", "", category)
    law_slug = KOSHA_LAW_SLUG_BY_CODE.get(raw_cat) or KOSHA_LAW_SLUG_ALIASES.get(cat_compact, "")
    if law_slug:
        # (a) 별표 또는 서식 번호 추출: [별표 24], 별표 13의2, [서식 55] 등
        annex_match = re.search(r"(별표|서식)\s*(\d+(?:\s*의\s*\d+)?)", title)
        if annex_match:
            annex_kind = annex_match.group(1)
            annex_num = re.sub(r"\s+", "", annex_match.group(2))
            return _encode_law_go_kr_url(f"/법령별표서식/({law_slug},{annex_kind}{annex_num})")

        # (b) 조문 번호 추출: 제561조, 제427조의2 등
        article_match = re.search(r"(제\s*\d+\s*조(?:\s*의\s*\d+)?)", title)
        if article_match:
            article_no = re.sub(r"\s+", "", article_match.group(1))
            return _encode_law_go_kr_url(f"/법령/{law_slug}/{article_no}")

        # (c) 일반 법령 항목
        return _encode_law_go_kr_url(f"/법령/{law_slug}")

    # 3) 고시·훈령·예규(행정규칙) 항목 (카테고리 코드 5)
    if raw_cat == "5" or any(k in category for k in ("고시", "훈령", "예규", "행정규칙")):
        # 제목에 조문/별표 꼬리표가 붙어 있으면 행정규칙 본명만 깔끔히 분리
        rule_name = re.split(r"\s*(?:\[(?:별표|서식)|제\s*\d+\s*조)", title)[0].strip()
        rule_slug = re.sub(r"\s+", "", rule_name or title)
        if rule_slug:
            return _encode_law_go_kr_url(f"/행정규칙/{rule_slug}")
        return "https://www.law.go.kr/"

    # 4) KOSHA GUIDE(7) 또는 미디어(6) 및 기타: 폐지된 구형 URL 대신 신규 산업안전포털 공식 경로 사용
    if real_guide_code or raw_cat == "7" or "kosha guide" in category.lower() or "기술지침" in category:
        return KOSHA_PORTAL_GUIDE_URL

    # 미디어 자료 및 기타 항목은 안전보건공단 공식 스마트검색 포털로 연결
    return "https://smartsearch.kosha.or.kr/"


def _find_candidate_dict_lists(obj: Any, depth: int = 0) -> List[Dict[str, Any]]:
    """
    공공데이터포털 / KOSHA smartSearch JSON·XML 응답 구조에서
    실제 검색 결과 레코드(dict 목록)를 추출합니다. 결과가 1건(dict)인 경우도 정상 처리합니다.
    """
    if depth > 5 or obj is None:
        return []
    if isinstance(obj, list):
        return [x for x in obj if isinstance(x, dict)]
    if isinstance(obj, dict):
        # 1) 표준 공공데이터포털 경로 우선 확인 (response.body.items.item)
        if "response" in obj and isinstance(obj["response"], dict):
            body = obj["response"].get("body")
            if isinstance(body, dict):
                items_node = body.get("items")
                if isinstance(items_node, dict) and "item" in items_node:
                    return [x for x in ensure_list(items_node.get("item")) if isinstance(x, dict)]
                if isinstance(items_node, list):
                    return [x for x in items_node if isinstance(x, dict)]

        # 2) 단일 결과 레코드 dict 자체인 경우 (1건만 반환될 때)
        if any(k in obj for k in ("doc_id", "title", "content", "highlight_content", "filepath", "guideNm")):
            return [obj]

        for key in ("item", "items", "list", "data", "result", "results", "docs", "records", "rows", "smartSearch"):
            if key in obj:
                found = _find_candidate_dict_lists(obj[key], depth + 1)
                if found:
                    return found
        for key in ("response", "body"):
            if key in obj:
                found = _find_candidate_dict_lists(obj[key], depth + 1)
                if found:
                    return found
    return []


def _clean_kosha_guide_title(raw_title: str) -> str:
    """
    KOSHA GUIDE 제목에서 내부 관리번호 접두사(KOSHA07_...)와 끝의 지침번호 괄호((P-102-2023) 등)를
    제거해 안전보건공단 기술지침 검색에 바로 쓸 수 있는 순수 지침명을 추출합니다.
    """
    text_val = _strip_html_tags(raw_title)
    if not text_val:
        return ""
    # 1) 앞쪽 내부 관리번호 접두사 제거 (예: KOSHA07_12345_1, [KOSHA07_...])
    text_val = re.sub(r"^(?:\[?\s*KOSHA\d+[_A-Za-z0-9-]*\s*\]?\s*[-:|/]?\s*)+", "", text_val, flags=re.IGNORECASE)
    # 2) 끝쪽 지침번호 괄호/대괄호 제거 (예: (P-102-2023), [KOSHA GUIDE D-35-2020])
    text_val = re.sub(
        r"\s*[\(\[]\s*(?:KOSHA\s*(?:GUIDE|CODE)?\s*)?[A-Z]-\d{1,3}-\d{4}\s*[\)\]]\s*$",
        "",
        text_val,
        flags=re.IGNORECASE,
    )
    # 3) 끝쪽 괄호 없는 지침번호 꼬리표 제거 (예: - P-102-2023)
    text_val = re.sub(
        r"\s*[-:|]?\s*(?:KOSHA\s*(?:GUIDE|CODE)?\s*)?[A-Z]-\d{1,3}-\d{4}\s*$",
        "",
        text_val,
        flags=re.IGNORECASE,
    )
    # 4) 중간에 남은 내부 관리번호 토큰 제거
    text_val = re.sub(r"\bKOSHA\d+_[A-Za-z0-9_-]+\b", "", text_val, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text_val).strip(" -:|/")


def _build_kosha_guide_portal_link(entry: Dict[str, Any]) -> str:
    """
    KOSHA GUIDE 항목의 공식 원문 링크를 결정합니다.
    1) API 응답 내 http:// 또는 https://로 시작하는 실제 파일/원문 링크가 있으면 최우선 사용 (폐지된 구형 경로 제외)
    2) 없으면 안전보건공단 신규 산업안전포털 공식 기술지원규정(KOSHA GUIDE) 검색 페이지로 연결
    """
    direct_url = _find_direct_web_url_in_entry(entry)
    if direct_url and "guidanceSearch.do" not in direct_url:
        return direct_url
    return KOSHA_PORTAL_GUIDE_URL


KOSHA_OBSOLETE_STATUS_KEYS = (
    "abolishYn",
    "abolish_yn",
    "delYn",
    "del_yn",
    "useYn",
    "use_yn",
    "status",
    "state",
    "stateNm",
    "statusNm",
    "gubun",
    "폐지여부",
    "상태",
    "사용여부",
    "유효여부",
    "시행상태",
)

KOSHA_OBSOLETE_STRONG_RE = re.compile(
    r"(\(\s*폐지\s*\)|\[\s*폐지\s*\]|폐지됨|효력\s*상실|사용\s*중지|폐지\s*지침|폐지된\s*지침|폐지되었습니다|폐지되었다|본\s*지침은\s*폐지|이\s*지침은\s*폐지)",
    flags=re.IGNORECASE,
)


def _is_obsolete_kosha_guide(
    entry: Dict[str, Any],
    raw_title: str = "",
    category: str = "",
    body_full: str = "",
) -> bool:
    """
    KOSHA 스마트검색 API 응답 항목이 '폐지(효력상실)' 지침인지 판별합니다.
    - 제목·구분·상태/여부 필드·본문 및 기타 필드에 폐지 표시('폐지', '(폐지)', '[폐지]', '폐지됨', '효력상실' 등)가
      있으면 True를 반환하여 검색 목록과 상세 보기에서 제외합니다.
    """
    # 1) 상태/여부 전용 필드 점검
    for key in KOSHA_OBSOLETE_STATUS_KEYS:
        if key not in entry or entry.get(key) is None:
            continue
        val_str = _strip_html_tags(str(entry.get(key))).strip()
        val_low = val_str.lower()
        if key in ("abolishYn", "abolish_yn", "delYn", "del_yn", "폐지여부"):
            if val_low in ("y", "yes", "1", "true", "폐지", "폐지됨"):
                return True
        elif key in ("useYn", "use_yn", "사용여부", "유효여부"):
            if val_low in ("n", "no", "0", "false", "미사용", "폐지"):
                return True
        elif any(tok in val_str for tok in ("폐지", "효력상실", "효력 상실", "사용중지", "폐기")):
            return True

    # 2) 제목·구분 필드: '폐지' 단어 또는 효력상실 표기 포함 시 즉시 제외
    title_cat_blob = f"{raw_title} {category}"
    if any(tok in title_cat_blob for tok in ("폐지", "효력상실", "효력 상실", "사용중지")):
        return True

    # 3) 본문(머리말 200자 및 전체 본문) 점검
    if body_full:
        if KOSHA_OBSOLETE_STRONG_RE.search(body_full):
            return True
        head_body = body_full[:200]
        if re.search(r"(?:^|\s|[\(\[\-:|/])폐지(?:\s*[:：\(\[\-\d]|$|지침|됨)", head_body):
            return True

    # 4) entry의 나머지 모든 문자열 필드 점검
    for k, v in entry.items():
        if k in ("content", "highlight_content", "title", "sj", "guideNm", "docTitle", "category"):
            continue
        if isinstance(v, (str, int, float)):
            s_val = _strip_html_tags(str(v)).strip()
            if not s_val:
                continue
            if KOSHA_OBSOLETE_STRONG_RE.search(s_val) or (
                len(s_val) <= 60 and any(tok in s_val for tok in ("폐지", "효력상실"))
            ):
                return True

    return False


def _extract_kosha_items_from_parsed(
    parsed: Dict[str, Any],
    keyword: str,
    max_items: int = 10,
    kosha_guide_only: bool = True,
    exclude_obsolete: bool = True,
) -> Tuple[List[Dict[str, Any]], Optional[str], int]:
    """
    KOSHA 스마트검색(smartSearch) 공식 응답 명세(response.header / response.body.items.item)에서
    오류 코드를 점검하고 화면 출력용 항목 리스트를 추출합니다.
    - kosha_guide_only=True이면 응답의 category가 '7'(KOSHA GUIDE) 또는 '기술지침'인 항목만 엄격 필터링합니다.
    - exclude_obsolete=True이면 폐지/효력상실 지침을 제외하고, 제외된 건수(filtered_obsolete_count)를 함께 반환합니다.
    - 원문 보기 링크는 국가법령정보센터가 아니라 안전보건공단 신규 산업안전포털 기술지원규정 페이지로 연결합니다.
    """
    header = (
        parsed.get("response", {}).get("header")
        if isinstance(parsed.get("response"), dict)
        else parsed.get("header")
    )
    if isinstance(header, dict):
        res_code = str(header.get("resultCode", "")).strip()
        res_msg = str(header.get("resultMsg", "")).strip()
        if res_code and res_code not in ("00", "0", "200", "NORMAL_SERVICE", "OK"):
            return [], mask_sensitive_text(f"KOSHA API 응답 오류 (코드 {res_code}): {res_msg or '상세 메시지 없음'}"), 0

    top_code = str(parsed.get("resultCode") or parsed.get("errorCode") or "").strip()
    if top_code and top_code not in ("00", "0", "200", "NORMAL_SERVICE", "OK"):
        top_msg = str(parsed.get("resultMsg") or parsed.get("errorMsg") or parsed.get("message") or "").strip()
        return [], mask_sensitive_text(f"KOSHA API 응답 오류 (코드 {top_code}): {top_msg or '상세 메시지 없음'}"), 0

    raw_records = _find_candidate_dict_lists(parsed)
    items_out: List[Dict[str, Any]] = []
    filtered_obsolete_count = 0

    for idx, entry in enumerate(raw_records, start=1):
        if len(items_out) >= max_items:
            break

        raw_cat = str(
            entry.get("category")
            or entry.get("categoryNm")
            or entry.get("categoryName")
            or entry.get("gubun")
            or ""
        ).strip()
        category = KOSHA_CATEGORY_LABELS.get(raw_cat, raw_cat or "KOSHA GUIDE")

        # 2중 방어: 법령(1~5, 8~9, 11)이나 미디어(6)가 섞여 들어오지 않도록 KOSHA GUIDE만 필터링
        if kosha_guide_only:
            is_guide = (
                raw_cat == KOSHA_GUIDE_CATEGORY_CODE
                or "kosha guide" in category.lower()
                or "기술지침" in category
                or (not raw_cat)
            )
            if not is_guide:
                continue

        raw_title = _strip_html_tags(
            str(
                entry.get("title")
                or entry.get("sj")
                or entry.get("guideNm")
                or entry.get("docTitle")
                or entry.get("지침명")
                or ""
            )
        )
        rev_dt_raw = str(
            entry.get("revDt")
            or entry.get("enactDt")
            or entry.get("enfYd")
            or entry.get("regDt")
            or entry.get("updDt")
            or entry.get("개정일자")
            or ""
        ).strip()
        rev_dt = format_yyyymmdd(rev_dt_raw) if rev_dt_raw else "확인불가"

        body_raw = str(
            entry.get("content")
            or entry.get("highlight_content")
            or entry.get("cn")
            or entry.get("summary")
            or entry.get("text")
            or entry.get("내용")
            or ""
        )
        body_full = _clean_kosha_body_text(body_raw)
        highlight_clean = _clean_kosha_body_text(str(entry.get("highlight_content") or ""))
        if not body_full and highlight_clean:
            body_full = highlight_clean

        kw_field = _strip_html_tags(str(entry.get("keyword") or ""))

        if not raw_title and not body_full:
            continue
        if not raw_title:
            one_line = _strip_html_tags(body_full)
            raw_title = one_line[:80] + ("..." if len(one_line) > 80 else "")

        # 폐지된 KOSHA GUIDE 항목은 목록과 상세 보기에서 완전히 제외
        if exclude_obsolete and _is_obsolete_kosha_guide(
            entry=entry,
            raw_title=raw_title,
            category=category,
            body_full=body_full,
        ):
            filtered_obsolete_count += 1
            continue

        # 공식 KOSHA GUIDE 지침코드(예: P-102-2023) 및 순수 지침명 추출 (제목·본문·ID 모두 탐색)
        doc_id_raw = str(entry.get("doc_id") or entry.get("guideNo") or entry.get("koshaGuideNo") or "")
        code_match = re.search(r"\b([A-Z]-\d{1,3}-\d{4})\b", f"{raw_title} {doc_id_raw} {body_full}")
        real_guide_code = code_match.group(1) if code_match else ""
        pure_title = _clean_kosha_guide_title(raw_title) or raw_title

        # 지침번호에서 연도 추출 가능하고 날짜가 비어 있으면 보완 표시
        if rev_dt == "확인불가" and real_guide_code:
            rev_dt = f"{real_guide_code.split('-')[-1]}년 제·개정"

        display_no = real_guide_code or "포털 지침명 검색"

        # 원문 보기 링크: API 응답 내 실제 http(s) URL 우선, 없으면 신규 산업안전포털 KOSHA GUIDE 검색 페이지
        if kosha_guide_only or raw_cat == KOSHA_GUIDE_CATEGORY_CODE:
            link = _build_kosha_guide_portal_link(entry)
        else:
            link = _build_kosha_item_link(
                entry=entry,
                raw_cat=raw_cat,
                category=category,
                title=pure_title,
                body_text=body_full,
                real_guide_code=real_guide_code,
            )

        # AI 요약·폴백 출력용 전체 텍스트 정리
        excerpt_lines = [
            f"- **KOSHA GUIDE 지침코드:** `{real_guide_code or '본문/포털 확인'}`",
            f"- **지침명:** {pure_title}",
        ]
        if body_full:
            excerpt_lines.append(f"\n**본문 전체 내용**\n\n{body_full}")
        else:
            excerpt_lines.append("\n상세 본문 텍스트 미제공 — 신규 산업안전포털에서 지침명을 붙여넣어 원문(PDF)을 확인하세요.")
        if kw_field:
            excerpt_lines.append(f"\n---\n- **연관 키워드:** {kw_field}")

        items_out.append(
            {
                "id": f"kosha_guide_{idx}_{real_guide_code or idx}",
                "source": "KOSHA GUIDE (공공API)",
                "title": pure_title,
                "category": "KOSHA GUIDE",
                "effective_date": rev_dt,
                "promulgation_info": display_no,
                "rev_type": "안전보건기술지침",
                "excerpt": "\n".join(excerpt_lines),
                "link": link,
                "is_kosha_guide": True,
                "guide_code": real_guide_code,
                "pure_title": pure_title,
                "body_full": body_full,
                "related_keywords": kw_field,
                "matched_annexes": [],
                "all_annexes": [],
            }
        )

    return items_out, None, filtered_obsolete_count


def _call_kosha_smart_search(
    keyword: str,
    max_items: int = 10,
    category: str = KOSHA_GUIDE_CATEGORY_CODE,
    progress_callback=None,
) -> Tuple[List[Dict[str, Any]], List[str], List[str], List[Dict[str, Any]], int]:
    """
    공공데이터포털 한국산업안전보건공단 안전보건법령 스마트검색 API를 공식 가이드 명세에 100% 맞춰 호출합니다.
    - 필수 파라미터: serviceKey(Decoding 정규화), pageNo(>=1), numOfRows, searchValue, category(기본값 "7": KOSHA GUIDE 전용!)
    - 폐지된 지침을 제외하고도 충분한 현행 지침을 확보할 수 있도록 여유 건수(최대 30건)를 요청합니다.
    - 0건이거나 오류 발생 시 디버그 정보(마스킹된 URL/파라미터, HTTP 상태코드, 응답 원문 500자)를 기록합니다.
    - 반환값: (현행 항목 리스트, 로그, 오류, 디버그 목록, 제외된 폐지 지침 건수)
    """
    api_key = get_secret("DATA_GO_KR_API_KEY")
    kosha_api_url = resolve_kosha_api_url()
    search_param = get_secret("KOSHA_SEARCH_PARAM", DEFAULT_KOSHA_SEARCH_PARAM) or DEFAULT_KOSHA_SEARCH_PARAM
    effective_category = str(category if category not in (None, "") else KOSHA_GUIDE_CATEGORY_CODE).strip()

    items_out: List[Dict[str, Any]] = []
    logs: List[str] = []
    errors: List[str] = []
    debug_records: List[Dict[str, Any]] = []

    if not api_key or "여기에_" in api_key:
        logs.append("ℹ️ `DATA_GO_KR_API_KEY` 미설정 → 안전보건공단 공개 검색 보조 시도")
        return items_out, logs, errors, debug_records, 0

    if progress_callback:
        cat_label = KOSHA_CATEGORY_LABELS.get(effective_category, effective_category)
        progress_callback(f"📘 공공데이터포털 KOSHA GUIDE 조회 중 (category={effective_category} · {cat_label}): '{keyword}'")

    # Decoding 키로 정규화: requests가 1회만 URL-encode하므로 이중 인코딩(%25...) 원천 차단
    decoded_key = unquote(api_key.strip())
    fetch_rows = min(max(max_items * 2, 20), 30)
    req_params = clean_request_params(
        {
            "serviceKey": decoded_key,
            "pageNo": 1,
            "numOfRows": fetch_rows,
            search_param: keyword.strip(),
            "category": effective_category,
        }
    )

    resp, status_code, raw_text, http_err, final_url = http_get_safe_with_debug(
        kosha_api_url,
        params=req_params,
    )

    if http_err or resp is None:
        err_txt = f"공공데이터포털 KOSHA Guide API 호출 실패: {http_err}"
        errors.append(err_txt)
        logs.append(f"❌ {err_txt}")
        debug_records.append(
            build_debug_record(
                api_name=f"공공데이터포털 KOSHA GUIDE (category={effective_category})",
                url=final_url,
                params=req_params,
                status_code=status_code,
                response_text=raw_text,
                note=err_txt,
            )
        )
        return items_out, logs, errors, debug_records, 0

    parsed, parse_err = safe_parse_json_or_xml(resp)
    if parse_err or not parsed:
        err_txt = f"공공데이터포털 KOSHA Guide API 파싱 실패: {mask_sensitive_text(parse_err or '응답 파싱 실패')}"
        errors.append(err_txt)
        logs.append(f"⚠️ {err_txt}")
        debug_records.append(
            build_debug_record(
                api_name=f"공공데이터포털 KOSHA GUIDE (category={effective_category})",
                url=final_url,
                params=req_params,
                status_code=status_code,
                response_text=raw_text,
                note=err_txt,
            )
        )
        return items_out, logs, errors, debug_records, 0

    extracted, api_err, obsolete_filtered = _extract_kosha_items_from_parsed(
        parsed,
        keyword=keyword,
        max_items=max_items,
        kosha_guide_only=(effective_category == KOSHA_GUIDE_CATEGORY_CODE),
        exclude_obsolete=True,
    )
    if api_err:
        safe_api_err = mask_sensitive_text(api_err)
        errors.append(safe_api_err)
        logs.append(f"⚠️ {safe_api_err}")
        debug_records.append(
            build_debug_record(
                api_name=f"공공데이터포털 KOSHA GUIDE (category={effective_category})",
                url=final_url,
                params=req_params,
                status_code=status_code,
                response_text=raw_text,
                note=safe_api_err,
            )
        )
        return items_out, logs, errors, debug_records, obsolete_filtered

    items_out = extracted
    obsolete_note = f" (폐지 지침 {obsolete_filtered}건 제외)" if obsolete_filtered > 0 else ""
    logs.append(
        f"✅ 공공데이터포털 KOSHA GUIDE API('{keyword}', category={effective_category}): "
        f"현행 {len(items_out)}건 조회{obsolete_note}"
    )

    if len(items_out) == 0 and obsolete_filtered == 0:
        debug_records.append(
            build_debug_record(
                api_name=f"공공데이터포털 KOSHA GUIDE (category={effective_category})",
                url=final_url,
                params=req_params,
                status_code=status_code,
                response_text=raw_text,
                note=f"정상 응답(HTTP {status_code})이지만 KOSHA GUIDE 검색 결과 0건",
            )
        )

    return items_out, logs, errors, debug_records, obsolete_filtered


def module2_search_kosha_guides(
    chemical_name: str,
    process_overview: str,
    progress_callback=None,
) -> Tuple[str, List[str]]:
    """
    [2단계 모듈] 공공데이터포털 KOSHA 스마트검색 API를 우선 호출하여
    현행 KOSHA Guide(폐지 지침 제외) 및 안전보건 자료를 수집합니다.
    """
    logs: List[str] = []
    chem_main = re.split(r"[\s,(/]+", chemical_name.strip())[0] if chemical_name.strip() else "화학"
    search_terms = [chem_main, "공정안전", "화재폭발"]
    search_terms = list(dict.fromkeys([t for t in search_terms if len(t) >= 2]))[:3]

    collected_guides: List[str] = ["=== [2단계: KOSHA Guide 공공데이터 수집 원문] ==="]
    found_any = False
    seen_titles = set()

    # [방법 1] 공공데이터포털 KOSHA 스마트검색 API — KOSHA GUIDE 전용 카테고리(category=7) 현행 지침만 조회
    for term in search_terms:
        api_items, api_logs, _, _, _ = _call_kosha_smart_search(
            keyword=term,
            max_items=5,
            category=KOSHA_GUIDE_CATEGORY_CODE,
            progress_callback=(
                (lambda msg, t=term: progress_callback(f"📘 [2/3 단계] KOSHA GUIDE(category=7) 조회 중: '{t}'"))
                if progress_callback
                else None
            ),
        )
        logs.extend(api_logs)
        for item in api_items:
            dedup = (item["promulgation_info"], item["title"])
            if dedup in seen_titles:
                continue
            seen_titles.add(dedup)
            collected_guides.append(
                f"- [{item['promulgation_info']}] {item['title']} (구분: {item['category']} / 일자: {item['effective_date']})\n"
                f"  원문 요약: {item['excerpt'][:400]}"
            )
            found_any = True

    if not found_any:
        collected_guides.append(
            "- 매칭 결과 없음: [국가법령정보센터 직접 검색 요망] "
            f"(공공데이터포털 KOSHA Guide API 응답 없음 — 신규 산업안전포털 {KOSHA_PORTAL_GUIDE_URL} 에서 직접 확인)"
        )

    return "\n".join(collected_guides), logs


# ------------------------------------------------------------------------------
# [블록 9] 3단계 모듈: Gemini API 기반 개정 분석 및 대비표 생성 + 429/503 재시도
# 비유: 앞선 1·2단계 조사관들이 가져온 '공식 서류 뭉치'만 책상 위에 올려놓고,
#       "이 서류에 적힌 내용만 표로 깔끔하게 정리해! 서류에 없는 숫자는 절대 쓰지 마!"라고
#       엄격히 지시하는 AI 서기입니다. 통화 중(429/503)이면 잠시 쉬었다 다시 연결합니다.
# ------------------------------------------------------------------------------
STRICT_SCRIBE_SYSTEM_INSTRUCTION = """너는 제공된 [공공데이터 원문] 안에서만 정보를 가공하는 서기다. 최근 3년 이내 개정 사항을 포함하여 ① 3법 수직 법령 교차 검토표, ② KOSHA Guide 핵심 수치, ③ [구법 vs 신법] 핵심 변경 비교표를 마크다운으로 작성하라.

[할루시네이션(거짓 정보) 원천 차단 절대 규칙]
1. 반드시 사용자가 전달한 [공공데이터 원문] 텍스트 안에 실제로 존재하는 정보(법령명, 시행일자, 제개정구분, 조항 번호, 수치, KOSHA Guide 번호 및 내용)만 사용하여 보고서를 작성하라.
2. [공공데이터 원문]에 존재하지 않는 규정량, 인화점, 노출기준(TWA, STEL), 법 조항 번호(조·항·호), KOSHA Guide 번호, 개정 시행일은 너의 사전 지식으로 절대 임의로 덧붙이거나 지어내지 마라.
3. 공공 API 응답이 없거나 원문에서 해당 항목이 확인되지 않는 모든 칸에는 반드시 정확히 "[국가법령정보센터 직접 검색 요망]"이라고 표기하라.
4. 보고서는 현장 스마트폰에서 한눈에 보기 쉽게 간결한 마크다운 표와 불릿 포인트로 구성하라."""


def is_retryable_gemini_error(err: Exception) -> Tuple[bool, str]:
    """Gemini API 오류가 일시적 장애(429, 503 등)여서 재시도할 가치가 있는지 판별합니다."""
    err_msg = str(err).lower()
    if google_exceptions is not None:
        if isinstance(err, google_exceptions.ResourceExhausted):
            return True, "API 요청 한도 초과(429 Too Many Requests)"
        if isinstance(err, google_exceptions.ServiceUnavailable):
            return True, "AI 서버 일시 과부하(503 Service Unavailable)"
        if isinstance(err, google_exceptions.DeadlineExceeded):
            return True, "응답 대기 시간 초과(504 Deadline Exceeded)"
        if isinstance(err, google_exceptions.InternalServerError):
            return True, "AI 서버 내부 일시 오류(500 Internal Server Error)"

    if any(k in err_msg for k in ("429", "resource exhausted", "too many requests", "quota")):
        return True, "API 요청 한도 초과(429)"
    if any(k in err_msg for k in ("503", "service unavailable", "overloaded")):
        return True, "AI 서버 일시 혼잡(503)"
    if any(k in err_msg for k in ("504", "deadline", "timeout")):
        return True, "네트워크 응답 지연(Timeout)"
    if "500" in err_msg or "internal" in err_msg:
        return True, "AI 서버 일시 오류(500)"
    return False, str(err)


def module3_generate_grounded_report(
    client_name: str,
    review_date: str,
    chemical_name: str,
    handling_volume: str,
    process_overview: str,
    raw_public_data: str,
    model_name: str,
    max_retries: int = 4,
    base_delay: float = 2.5,
) -> str:
    """
    [3단계 모듈] 1·2단계에서 수집한 공공데이터 원문만 Gemini API에 주입하여
    할루시네이션이 차단된 마크다운 보고서를 생성합니다. (429/503 지수 백오프 재시도 포함)
    """
    api_key = get_secret("GEMINI_API_KEY")
    genai.configure(api_key=api_key)

    model = genai.GenerativeModel(
        model_name=model_name,
        system_instruction=STRICT_SCRIBE_SYSTEM_INSTRUCTION,
        generation_config={
            "temperature": 0.0,  # 창의성 0: 원문 복사·정리 정확도를 극대화
            "top_p": 0.85,
        },
    )

    user_prompt = f"""아래 [현장 검토 조건]과 [공공데이터 원문]만을 근거로 마크다운 보고서를 작성하세요.
※ 경고: [공공데이터 원문]에 없는 수치(규정량, 인화점, TWA/STEL 등), 조항 번호, KOSHA Guide 번호는 절대 추측하거나 추가하지 말고, 반드시 "[국가법령정보센터 직접 검색 요망]"으로 표기하세요.

[현장 검토 조건]
- 검토 일자: {review_date}
- 고객사명: {client_name}
- 화학물질명(CAS No): {chemical_name}
- 일일/보유 취급량: {handling_volume}
- 공정 개요: {process_overview}

[공공데이터 원문]
{raw_public_data}

[필수 출력 구성]
1. ① 3법 수직 법령 교차 검토표 (산업안전보건법 / 화학물질관리법 / 위험물안전관리법 — 법·시행령·시행규칙·고시별 확인된 조항·인허가·설비기준·규정량·노출기준)
2. ② KOSHA Guide 핵심 수치 및 기술 권고사항
3. ③ [구법 vs 신법] 핵심 변경 비교표 (최근 3년 이내 개정 여부, 시행일자, 구법 vs 신법 핵심 변경 내용)
4. ④ 현장 지도사 확인 메모 (원문에서 미확인되어 직접 교차 확인이 필요한 항목 요약)
"""

    status_box = st.empty()
    last_err: Optional[Exception] = None

    for attempt in range(max_retries + 1):
        try:
            if attempt == 0:
                status_box.info("✍️ [3/3 단계] AI 서기가 수집된 공공데이터 원문만 바탕으로 보고서를 작성 중입니다...")
            else:
                status_box.info(f"🔄 AI 서버 재연결 시도 중... ({attempt}/{max_retries}회차)")

            response = model.generate_content(user_prompt)
            report_text = getattr(response, "text", None)
            if not report_text or not report_text.strip():
                raise ValueError("Gemini API가 빈 응답을 반환했습니다.")

            status_box.empty()
            return report_text.strip()

        except Exception as err:
            last_err = err
            retryable, reason = is_retryable_gemini_error(err)

            if retryable and attempt < max_retries:
                # 지수 백오프 + 랜덤 지터: 2.5초 -> 5초 -> 10초 -> 20초 (+0.5~1.5초)
                wait_sec = base_delay * (2 ** attempt) + random.uniform(0.5, 1.5)
                status_box.warning(
                    f"⚠️ {reason} 발생! 약 {wait_sec:.1f}초 후 자동 재시도합니다... ({attempt + 1}/{max_retries})"
                )
                time.sleep(wait_sec)
                continue

            status_box.empty()
            if not retryable:
                raise RuntimeError(
                    f"Gemini API 호출 오류(재시도 불가): {reason}\n"
                    f"- GEMINI_API_KEY 및 모델명({model_name})을 확인해 주세요."
                ) from err
            break

    raise RuntimeError(
        f"AI 서버 혼잡(429/503 등)으로 총 {max_retries + 1}회 시도했으나 실패했습니다. "
        f"잠시 후 다시 시도해 주세요. (마지막 오류: {last_err})"
    ) from last_err


# ------------------------------------------------------------------------------
# [블록 9-1] 빠른 법령·지침 검색 전용 엔진 (AI 미호출 원문 즉시 조회 + 선택적 Gemini 요약)
# 비유: 현장 정보를 길게 적지 않고 키워드 1개만 입력했을 때, AI 토큰을 쓰지 않고
#       국가법령정보센터와 KOSHA 도서관 책장만 먼저 훑어 실제 원문 목록을 보여주는 '빠른 색인기'입니다.
# ------------------------------------------------------------------------------
TARGET_LAW_FAMILIES = ("산업안전보건", "화학물질관리", "위험물안전관리", "중대재해")


def _law_hierarchy_rank(title: str) -> int:
    """법률 → 시행령 → 시행규칙 → 기타 규칙 순으로 보기 좋게 정렬하는 우선순위 계산기입니다."""
    if "시행규칙" in title:
        return 2
    if "시행령" in title:
        return 1
    if "규칙" in title:
        return 3
    return 0


def _build_law_web_link(api_target: str, mst_id: str, title: str, detail_link: str = "") -> str:
    """스마트폰 브라우저에서 바로 열 수 있는 국가법령정보센터 공식 원문 링크를 만듭니다."""
    if mst_id:
        if api_target == "law":
            return f"https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq={mst_id}"
        return f"https://www.law.go.kr/LSW/admRulLsInfoP.do?admRulSeq={mst_id}"
    if detail_link:
        if detail_link.startswith("http"):
            return detail_link
        return f"https://www.law.go.kr{detail_link}"
    folder = "법령" if api_target == "law" else "행정규칙"
    return f"https://www.law.go.kr/{folder}/{quote(title)}"


def _extract_law_list_or_error(
    parsed: Dict[str, Any],
    api_target: str,
) -> Tuple[List[Dict[str, Any]], int, Optional[str]]:
    """
    국가법령정보센터 JSON/XML 응답에서 법령 목록을 추출합니다.
    - resultCode가 "00"(또는 "0")이거나 resultMsg가 "success"(대소문자 무시)면 정상 응답으로 처리합니다.
    - totalCnt가 "0"이거나 law/admrul 키가 없으면 오류가 아니라 검색 결과 0건으로 처리합니다.
    - 결과가 1건(dict)이든 여러 건(list)이든 항상 리스트([dict, ...])로 통일합니다.
    - 진짜 실패 코드/메시지이거나 LawSearch/AdmRulSearch 루트 자체가 없을 때만 오류를 반환합니다.
    """
    if api_target == "law":
        candidate_roots = ("LawSearch",)
        candidate_item_keys = ("law",)
    elif api_target == "lsHistory":
        candidate_roots = ("LawSearch", "LsHistorySearch", "LawHistorySearch")
        candidate_item_keys = ("law", "lsHistory", "lawHistory")
    else:
        candidate_roots = ("AdmRulSearch",)
        candidate_item_keys = ("admrul",)
    expected_root = candidate_roots[0]

    # 정상 루트 키 존재 여부 검증 (대소문자 차이 방어)
    root = None
    lower_roots = {r.lower() for r in candidate_roots}
    for k, v in parsed.items():
        if str(k).lower() in lower_roots and isinstance(v, dict):
            root = v
            break

    if root is None:
        flat_msg = re.sub(r"\s+", " ", str(parsed))[:220]
        return (
            [],
            0,
            mask_sensitive_text(
                f"국가법령정보센터 비정상 응답('{expected_root}' 구조 없음 — OC 미승인·오류·IP 차단 확인 필요): {flat_msg}"
            ),
        )

    # 1) 명시적 에러 필드(errMsg, errorMsg, error) 확인
    for err_key in ("errMsg", "errorMsg", "error"):
        if root.get(err_key):
            return [], 0, mask_sensitive_text(f"국가법령정보센터 오류 응답: {root.get(err_key)}")

    # 2) resultCode / resultMsg 정상 여부 판별 ("00", "0" 또는 "success"는 정상!)
    res_code = str(root.get("resultCode", "")).strip()
    res_msg = str(root.get("resultMsg", "")).strip()
    ok_codes = {"00", "0", "200"}
    ok_msgs = {"success", "ok", "normal", "normal_service", "정상"}

    if res_code and res_code not in ok_codes:
        return [], 0, mask_sensitive_text(
            f"국가법령정보센터 오류 응답 (코드 {res_code}): {res_msg or '상세 메시지 없음'}"
        )
    if res_msg and res_msg.lower() not in ok_msgs:
        return [], 0, mask_sensitive_text(f"국가법령정보센터 오류 응답: {res_msg}")

    # 3) totalCnt 및 목록 안전 파싱 (0건은 오류 아님, 1건 dict / 다건 list 모두 list 통일)
    raw_val = None
    for ik in candidate_item_keys:
        if root.get(ik) is not None:
            raw_val = root.get(ik)
            break
    items = [x for x in ensure_list(raw_val) if isinstance(x, dict)]

    total_cnt_raw = root.get("totalCnt", len(items))
    try:
        total_cnt = int(str(total_cnt_raw).strip())
    except ValueError:
        total_cnt = len(items)

    if total_cnt == 0 or not items:
        return [], 0, None

    return items, total_cnt, None


def _normalize_law_file_url(raw_link: Any) -> str:
    """국가법령정보센터 별표·서식 상대경로(/LSW/flDownload.do?...)를 즉시 클릭 가능한 전체 URL로 보정합니다."""
    link = str(raw_link or "").strip()
    if not link:
        return ""
    if link.startswith("http://") or link.startswith("https://"):
        return link
    if link.startswith("/"):
        return f"https://www.law.go.kr{link}"
    return f"https://www.law.go.kr/{link}"


def _flatten_annex_content(raw_content: Any) -> str:
    """별표내용이 문자열·중첩 리스트·딕셔너리 어떤 형태로 오든 줄바꿈을 보존해 읽기 좋은 텍스트로 평탄화합니다."""
    if raw_content is None:
        return ""
    if isinstance(raw_content, str):
        return _clean_kosha_body_text(raw_content)
    if isinstance(raw_content, list):
        parts = [_flatten_annex_content(x) for x in raw_content]
        return "\n".join([p for p in parts if p])
    if isinstance(raw_content, dict):
        parts = [_flatten_annex_content(v) for v in raw_content.values()]
        return "\n".join([p for p in parts if p])
    return str(raw_content).strip()


def _format_annex_number(raw_no: Any, branch_no: Any = "") -> str:
    """'0012' → '12', 가지번호 '02' → '12의2' 형태로 별표·서식 번호를 깔끔하게 정리합니다."""
    no_str = str(raw_no or "").strip()
    branch_str = str(branch_no or "").strip()
    if no_str.isdigit():
        no_str = str(int(no_str))
    if branch_str.isdigit():
        branch_int = int(branch_str)
        branch_str = str(branch_int) if branch_int > 0 else ""
    if no_str and branch_str:
        return f"{no_str}의{branch_str}"
    return no_str


def _extract_snippet_around_keyword(text_val: str, keywords: List[str], max_len: int = 320) -> str:
    """본문 텍스트에서 검색 키워드가 처음 등장하는 위치 앞뒤로 핵심 구절을 발췌합니다."""
    clean = re.sub(r"\s+", " ", text_val or "").strip()
    if not clean:
        return ""
    lower_clean = clean.lower()
    for kw in keywords:
        if not kw:
            continue
        pos = lower_clean.find(kw.lower())
        if pos != -1:
            start = max(0, pos - 90)
            end = min(len(clean), pos + max_len - 90)
            prefix = "..." if start > 0 else ""
            suffix = "..." if end < len(clean) else ""
            return f"{prefix}{clean[start:end]}{suffix}"
    return clean[:max_len] + ("..." if len(clean) > max_len else "")


def _extract_annexes_from_law_detail(
    detail_parsed: Dict[str, Any],
    keywords: List[str],
) -> Tuple[List[Dict[str, str]], List[Dict[str, str]]]:
    """
    lawService.do 응답(법령·행정규칙 본문) 내부의 `별표` → `별표단위`를 파싱합니다.
    - 단일 항목(dict)과 복수 항목(list)을 모두 안전하게 처리합니다.
    - 검색 키워드가 `별표제목(별표명)` 또는 `별표내용`에 일치하는 항목(matched_annexes)과
      전체 별표·서식 목록(all_annexes)을 각각 반환합니다.
    """
    if not isinstance(detail_parsed, dict):
        return [], []

    # 법령(법령.별표) / 행정규칙(AdmRulService.별표 또는 행정규칙.별표) / 최상위(별표) 모두 탐색
    container = (
        detail_parsed.get("법령")
        or detail_parsed.get("AdmRulService")
        or detail_parsed.get("행정규칙")
        or detail_parsed
    )
    if not isinstance(container, dict):
        return [], []

    annex_root = container.get("별표")
    if not annex_root:
        return [], []

    if isinstance(annex_root, dict):
        raw_units = ensure_list(annex_root.get("별표단위"))
    else:
        raw_units = ensure_list(annex_root)

    matched_annexes: List[Dict[str, str]] = []
    all_annexes: List[Dict[str, str]] = []
    clean_keywords = [k.strip() for k in keywords if k and k.strip()]

    for idx, unit in enumerate(raw_units, start=1):
        if not isinstance(unit, dict):
            continue
        annex_type = str(unit.get("별표구분") or unit.get("별표종류") or "별표").strip()
        annex_no = _format_annex_number(unit.get("별표번호"), unit.get("별표가지번호"))
        raw_title = _strip_html_tags(str(unit.get("별표제목") or unit.get("별표명") or ""))
        label_prefix = f"[{annex_type} {annex_no}]" if annex_no else f"[{annex_type}]"
        title = raw_title or f"{annex_type} {annex_no or idx}"
        full_label = f"{label_prefix} {title}" if raw_title else label_prefix

        content_text = _flatten_annex_content(unit.get("별표내용"))
        pdf_link = _normalize_law_file_url(unit.get("별표서식PDF파일링크"))
        hwp_link = _normalize_law_file_url(unit.get("별표서식파일링크"))

        annex_record = {
            "label": full_label,
            "type": annex_type,
            "number": annex_no,
            "title": title,
            "pdf_link": pdf_link,
            "hwp_link": hwp_link,
            "snippet": "",
        }
        all_annexes.append(annex_record)

        haystack = f"{title} {content_text}".lower()
        if any(kw.lower() in haystack for kw in clean_keywords):
            snippet = _extract_snippet_around_keyword(content_text, clean_keywords, max_len=300)
            matched_item = dict(annex_record)
            matched_item["snippet"] = (
                snippet
                if snippet
                else "별표 제목에 키워드가 일치합니다. (이미지·표 형식 별표는 PDF/HWP 링크로 바로 확인하세요.)"
            )
            matched_annexes.append(matched_item)

    return matched_annexes, all_annexes


def _extract_annex_search_list_or_error(
    parsed: Dict[str, Any],
    api_target: str,
) -> Tuple[List[Dict[str, Any]], int, Optional[str]]:
    """
    국가법령정보센터 별표·서식 전용 검색(target=licbyl, admbyl) 응답을 파싱합니다.
    - 루트명(licBylSearch / admBylSearch)과 결과코드(00/success)를 안전하게 판별합니다.
    - 1건(dict)과 다건(list), 0건 모두 안전하게 처리합니다.
    """
    expected_roots = (
        ("licbylsearch", "lawbylsearch")
        if api_target == "licbyl"
        else ("admbylsearch", "admrulbylsearch")
    )
    item_keys = ("licbyl", "byl") if api_target == "licbyl" else ("admbyl", "byl")

    root = None
    for k, v in parsed.items():
        if str(k).lower() in expected_roots and isinstance(v, dict):
            root = v
            break

    if root is None:
        flat_msg = re.sub(r"\s+", " ", str(parsed))[:220]
        return (
            [],
            0,
            mask_sensitive_text(f"별표·서식 전용 검색({api_target}) 비정상 응답 구조: {flat_msg}"),
        )

    for err_key in ("errMsg", "errorMsg", "error"):
        if root.get(err_key):
            return [], 0, mask_sensitive_text(f"별표·서식 전용 검색({api_target}) 오류: {root.get(err_key)}")

    res_code = str(root.get("resultCode", "")).strip()
    res_msg = str(root.get("resultMsg", "")).strip()
    if res_code and res_code not in {"00", "0", "200"}:
        return [], 0, mask_sensitive_text(
            f"별표·서식 전용 검색({api_target}) 오류 (코드 {res_code}): {res_msg or '상세 메시지 없음'}"
        )
    if res_msg and res_msg.lower() not in {"success", "ok", "normal", "normal_service", "정상"}:
        return [], 0, mask_sensitive_text(f"별표·서식 전용 검색({api_target}) 오류: {res_msg}")

    raw_val = None
    for ik in item_keys:
        for rk, rv in root.items():
            if str(rk).lower() == ik:
                raw_val = rv
                break
        if raw_val is not None:
            break

    items = [x for x in ensure_list(raw_val) if isinstance(x, dict)]
    total_cnt_raw = root.get("totalCnt", len(items))
    try:
        total_cnt = int(str(total_cnt_raw).strip())
    except ValueError:
        total_cnt = len(items)

    if total_cnt == 0 or not items:
        return [], 0, None
    return items, total_cnt, None


def quick_search_public_annexes(
    keyword: str,
    progress_callback=None,
    max_items: int = 10,
) -> Tuple[List[Dict[str, Any]], List[str], List[str], List[Dict[str, Any]]]:
    """
    [빠른 검색 - 국가법령정보센터 별표·서식 전용 검색 API (licbyl, admbyl)]
    - target=licbyl (법령 별표·서식) / target=admbyl (행정규칙 별표·서식)으로 키워드를 직접 조회합니다.
    - open.law.go.kr 신청 설정에서 '별표·서식' 미체크/미승인으로 실패하더라도 앱이 멈추지 않고
      친절한 참고 메시지만 남깁니다.
    """
    oc_code = get_secret("LAW_API_OC")
    items_out: List[Dict[str, Any]] = []
    logs: List[str] = []
    errors: List[str] = []
    debug_records: List[Dict[str, Any]] = []
    had_api_failure = False

    if not oc_code or "여기에_" in oc_code:
        logs.append("⚠️ LAW_API_OC 미설정 → 별표·서식 전용 검색(licbyl/admbyl) 생략")
        return items_out, logs, errors, debug_records

    seen_ids = set()
    priority_entries: List[Dict[str, Any]] = []
    other_entries: List[Dict[str, Any]] = []

    for api_target, source_label in (("licbyl", "법령 별표·서식"), ("admbyl", "행정규칙 별표·서식")):
        if progress_callback:
            progress_callback(f"📎 국가법령정보센터 {source_label}({api_target}) 검색 중: '{keyword}'")

        byl_params = clean_request_params(
            {"OC": oc_code, "target": api_target, "type": "JSON", "query": keyword.strip(), "display": 20}
        )
        resp, status_code, raw_text, http_err, final_url = http_get_safe_with_debug(LAW_SEARCH_URL, params=byl_params)
        if http_err or resp is None:
            had_api_failure = True
            logs.append(f"⚠️ {source_label}({api_target}) 호출 실패: {http_err}")
            debug_records.append(build_debug_record(f"국가법령정보센터 ({source_label} {api_target})", final_url, byl_params, status_code, raw_text, str(http_err)))
            continue

        parsed, parse_err = safe_parse_json_or_xml(resp)
        if parse_err or not parsed:
            had_api_failure = True
            logs.append(f"⚠️ {source_label}({api_target}) 파싱 실패: {mask_sensitive_text(parse_err)}")
            debug_records.append(build_debug_record(f"국가법령정보센터 ({source_label} {api_target})", final_url, byl_params, status_code, raw_text, str(parse_err)))
            continue

        raw_list, _, struct_err = _extract_annex_search_list_or_error(parsed, api_target)
        if struct_err:
            had_api_failure = True
            logs.append(f"⚠️ {struct_err}")
            debug_records.append(build_debug_record(f"국가법령정보센터 ({source_label} {api_target})", final_url, byl_params, status_code, raw_text, struct_err))
            continue

        added_here = 0
        for idx, entry in enumerate(raw_list, start=1):
            byl_seq = str(entry.get("별표일련번호") or "").strip()
            byl_name = _strip_html_tags(str(entry.get("별표명") or entry.get("별표제목") or ""))
            rel_law_name = _strip_html_tags(str(entry.get("관련법령명") or entry.get("관련행정규칙명") or ""))
            byl_type = str(entry.get("별표종류") or entry.get("별표구분") or "별표").strip()
            byl_no = _format_annex_number(entry.get("별표번호"), entry.get("별표가지번호"))
            if not byl_name and not rel_law_name:
                continue

            dedup_key = (api_target, byl_seq or f"{rel_law_name}_{byl_name}")
            if dedup_key in seen_ids:
                continue
            seen_ids.add(dedup_key)

            pdf_link = _normalize_law_file_url(entry.get("별표서식PDF파일링크"))
            hwp_link = _normalize_law_file_url(entry.get("별표서식파일링크"))
            detail_link = _normalize_law_file_url(entry.get("별표법령상세링크") or entry.get("별표행정규칙상세링크"))
            rel_mst = str(entry.get("관련법령일련번호") or entry.get("관련행정규칙일련번호") or "").strip()
            if not detail_link and rel_mst:
                detail_link = _build_law_web_link("law" if api_target == "licbyl" else "admrul", rel_mst, rel_law_name or byl_name)

            # 결과 테이블 '원문 링크'에는 PDF 우선 → HWP → 상세링크 순으로 연결
            primary_link = pdf_link or hwp_link or detail_link or _build_law_web_link("law", "", rel_law_name or byl_name)

            prom_date = format_yyyymmdd(entry.get("공포일자") or entry.get("발령일자") or entry.get("시행일자") or "")
            prom_no = str(entry.get("공포번호") or entry.get("발령번호") or "").strip()
            prom_info = f"제{prom_no}호 ({prom_date})" if prom_no else (byl_seq or prom_date)
            cat_label = f"{byl_type} {byl_no}".strip() if byl_no else byl_type
            display_title = f"[{rel_law_name}] {byl_name}" if (rel_law_name and rel_law_name not in byl_name) else (byl_name or rel_law_name)

            link_badges = []
            if pdf_link:
                link_badges.append(f"📄 [PDF 보기]({pdf_link})")
            if hwp_link:
                link_badges.append(f"📝 [HWP 다운로드]({hwp_link})")
            if detail_link:
                link_badges.append(f"🔗 [관련 법령 원문]({detail_link})")

            dept = str(entry.get("소관부처명") or "").strip()
            excerpt_lines = [
                f"- **관련 법령/규칙:** {rel_law_name or '미표기'}" + (f" (소관: {dept})" if dept else ""),
                f"- **별표·서식 명칭:** {byl_name} ({cat_label})",
                f"- **바로가기:** {' | '.join(link_badges) if link_badges else '제공된 파일 링크 없음'}",
            ]

            record: Dict[str, Any] = {
                "id": f"{api_target}_{byl_seq or idx}",
                "source": source_label,
                "title": display_title,
                "category": cat_label,
                "effective_date": prom_date,
                "promulgation_info": prom_info,
                "rev_type": str(entry.get("제개정구분명") or "별표·서식").strip(),
                "excerpt": "\n".join(excerpt_lines),
                "link": primary_link,
                "pdf_link": pdf_link,
                "hwp_link": hwp_link,
                "related_law_link": detail_link,
                "api_target": api_target,
                "mst_id": rel_mst,
                "law_id": str(entry.get("관련법령ID") or entry.get("관련행정규칙ID") or "").strip(),
                "byl_seq": byl_seq,
                "matched_annexes": [],
                "all_annexes": [],
            }

            if any(fam in f"{rel_law_name} {byl_name}" for fam in TARGET_LAW_FAMILIES):
                priority_entries.append(record)
            else:
                other_entries.append(record)
            added_here += 1

        logs.append(f"✅ 국가법령정보센터 {source_label}({api_target}): {added_here}건 조회")

    if had_api_failure:
        errors.append(
            "별표·서식 전용 검색은 open.law.go.kr API 신청에서 '별표·서식' 체크가 필요할 수 있습니다. "
            "(기존 법령 조회 결과 및 본문 내 별표·서식 바로가기는 정상 이용 가능합니다.)"
        )

    items_out = (priority_entries + other_entries)[:max_items]
    return items_out, logs, errors, debug_records


def quick_search_public_laws(
    keyword: str,
    progress_callback=None,
    max_items: int = 10,
) -> Tuple[List[Dict[str, str]], List[str], List[str], List[Dict[str, Any]]]:
    """
    [빠른 검색 - 국가법령정보센터 (제목 + 본문 검색 통합 + 상세 디버그)]
    Gemini를 호출하지 않고, 키워드 1개로 국가법령정보센터 Open API에서
    1) 법령명 검색(search=1) → 2) 법령 본문 검색(search=2, display=100, 최대 3페이지) →
    3) 행정규칙·고시 제목/본문 검색(search=1, 2)을 순차 조회합니다.
    - 1건(dict) 응답도 정상 1건으로 처리합니다.
    - HTML 안내 페이지/미승인/파싱 실패 또는 0건 시 요청 URL·마스킹된 파라미터·HTTP 상태코드·응답 500자를 기록합니다.
    """
    oc_code = get_secret("LAW_API_OC")
    items_out: List[Dict[str, str]] = []
    logs: List[str] = []
    errors: List[str] = []
    debug_records: List[Dict[str, Any]] = []
    captured_zero_debug: List[Dict[str, Any]] = []

    if not oc_code or "여기에_" in oc_code:
        msg = "국가법령정보센터 Open API 인증코드(`LAW_API_OC`)가 `.streamlit/secrets.toml`에 설정되지 않았습니다."
        errors.append(msg)
        logs.append(f"⚠️ {msg}")
        return items_out, logs, errors, debug_records

    seen_keys = set()
    priority_candidates: List[Tuple[int, str, Dict[str, Any]]] = []
    admrul_candidates: List[Tuple[int, str, Dict[str, Any]]] = []
    secondary_candidates: List[Tuple[int, str, Dict[str, Any]]] = []

    def _register_entries(api_target: str, raw_list: List[Dict[str, Any]]) -> Tuple[int, int]:
        name_field = "법령명한글" if api_target == "law" else "행정규칙명"
        mst_field = "법령일련번호" if api_target == "law" else "행정규칙일련번호"
        id_field = "법령ID" if api_target == "law" else "행정규칙ID"
        total_added = 0
        priority_added = 0

        # 동일 법령ID가 현행·시행예정 등으로 중복 내려올 때 '현행' 법령을 우선 채택
        ordered_list = sorted(
            [e for e in raw_list if isinstance(e, dict)],
            key=lambda e: 0 if str(e.get("현행연혁코드", "")).strip() == "현행" else 1,
        )

        for entry in ordered_list:
            title = str(entry.get(name_field, "")).strip()
            mst_id = str(entry.get(mst_field, "")).strip()
            law_id = str(entry.get(id_field, "")).strip()
            if not title:
                continue

            # 법령일련번호(MST) 또는 법령ID 기준으로 search=1 / search=2 간 중복 완전 제거
            dedup_keys = []
            if law_id:
                dedup_keys.append((api_target, "id", law_id))
            if mst_id:
                dedup_keys.append((api_target, "mst", mst_id))
            if not dedup_keys:
                dedup_keys.append((api_target, "title", title))

            if any(k in seen_keys for k in dedup_keys):
                continue
            for k in dedup_keys:
                seen_keys.add(k)
            total_added += 1

            is_priority_family = any(fam in title for fam in TARGET_LAW_FAMILIES)
            if api_target == "law":
                if is_priority_family:
                    priority_candidates.append((_law_hierarchy_rank(title), api_target, entry))
                    priority_added += 1
                else:
                    secondary_candidates.append((_law_hierarchy_rank(title), api_target, entry))
            else:
                admrul_candidates.append((0 if is_priority_family else 1, api_target, entry))
        return total_added, priority_added

    # [1단계] 법령명 검색 (search=1, target=law는 기본 현행법령)
    if progress_callback:
        progress_callback(f"📜 국가법령정보센터 법령명 검색(search=1) 중: '{keyword}'")
    title_params = clean_request_params(
        {"OC": oc_code, "target": "law", "type": "JSON", "search": 1, "query": keyword.strip(), "display": 50}
    )
    resp_t, st_t, raw_t_txt, err_http_t, url_t = http_get_safe_with_debug(LAW_SEARCH_URL, params=title_params)
    if err_http_t or resp_t is None:
        msg = f"국가법령정보센터 법령명 검색(search=1) 호출 실패: {err_http_t}"
        errors.append(msg)
        logs.append(f"❌ {msg}")
        debug_records.append(build_debug_record("국가법령정보센터 (법령명 search=1)", url_t, title_params, st_t, raw_t_txt, msg))
    else:
        parsed_t, parse_err_t = safe_parse_json_or_xml(resp_t)
        if parse_err_t or not parsed_t:
            msg = f"국가법령정보센터 법령명 검색(search=1) 오류: {mask_sensitive_text(parse_err_t)}"
            errors.append(msg)
            logs.append(f"⚠️ {msg}")
            debug_records.append(build_debug_record("국가법령정보센터 (법령명 search=1)", url_t, title_params, st_t, raw_t_txt, msg))
        else:
            raw_t, _, struct_err_t = _extract_law_list_or_error(parsed_t, "law")
            if struct_err_t:
                errors.append(struct_err_t)
                logs.append(f"⚠️ {struct_err_t}")
                debug_records.append(build_debug_record("국가법령정보센터 (법령명 search=1)", url_t, title_params, st_t, raw_t_txt, struct_err_t))
            else:
                added_t, pri_t = _register_entries("law", raw_t)
                logs.append(f"✅ 법령명 검색(search=1): 전체 {added_t}건 (화공안전 핵심 법령 {pri_t}건)")
                if added_t == 0:
                    captured_zero_debug.append(
                        build_debug_record("국가법령정보센터 (법령명 search=1)", url_t, title_params, st_t, raw_t_txt, "정상 응답이지만 검색 결과 0건")
                    )

    # [2단계] 법령 본문 검색 (search=2, display=100, 최대 3페이지까지 순회)
    max_body_pages = 3
    body_total_added = 0
    body_pri_added = 0
    for page_no in range(1, max_body_pages + 1):
        if progress_callback:
            progress_callback(f"📜 국가법령정보센터 본문 검색(search=2, {page_no}쪽) 중: '{keyword}'")
        body_params = clean_request_params(
            {
                "OC": oc_code,
                "target": "law",
                "type": "JSON",
                "search": 2,
                "query": keyword.strip(),
                "display": 100,
                "page": page_no,
            }
        )
        resp_b, st_b, raw_b_txt, err_http_b, url_b = http_get_safe_with_debug(LAW_SEARCH_URL, params=body_params)
        if err_http_b or resp_b is None:
            msg = f"국가법령정보센터 본문 검색(search=2, {page_no}쪽) 호출 실패: {err_http_b}"
            if page_no == 1:
                errors.append(msg)
                debug_records.append(build_debug_record("국가법령정보센터 (본문 search=2)", url_b, body_params, st_b, raw_b_txt, msg))
            logs.append(f"❌ {msg}")
            break

        parsed_b, parse_err_b = safe_parse_json_or_xml(resp_b)
        if parse_err_b or not parsed_b:
            msg = f"국가법령정보센터 본문 검색(search=2, {page_no}쪽) 오류: {mask_sensitive_text(parse_err_b)}"
            if page_no == 1:
                errors.append(msg)
                debug_records.append(build_debug_record("국가법령정보센터 (본문 search=2)", url_b, body_params, st_b, raw_b_txt, msg))
            logs.append(f"⚠️ {msg}")
            break

        raw_b, total_cnt_b, struct_err_b = _extract_law_list_or_error(parsed_b, "law")
        if struct_err_b:
            if page_no == 1:
                errors.append(struct_err_b)
                debug_records.append(build_debug_record("국가법령정보센터 (본문 search=2)", url_b, body_params, st_b, raw_b_txt, struct_err_b))
            logs.append(f"⚠️ {struct_err_b}")
            break

        added_b, pri_b = _register_entries("law", raw_b)
        body_total_added += added_b
        body_pri_added += pri_b

        if page_no == 1 and added_b == 0:
            captured_zero_debug.append(
                build_debug_record("국가법령정보센터 (본문 search=2)", url_b, body_params, st_b, raw_b_txt, f"정상 응답(totalCnt={total_cnt_b})이지만 신규 일치 0건")
            )

        if len(raw_b) < 100 or page_no * 100 >= total_cnt_b:
            break

    logs.append(f"✅ 법령 본문 검색(search=2): 신규 {body_total_added}건 (화공안전 핵심 법령 {body_pri_added}건)")

    # [3단계] 행정규칙·고시 검색 (제목 search=1 + 본문 search=2)
    for adm_search, adm_label in ((1, "제목"), (2, "본문")):
        if progress_callback:
            progress_callback(f"📜 국가법령정보센터 행정규칙·고시 {adm_label} 검색 중: '{keyword}'")
        adm_params = clean_request_params(
            {
                "OC": oc_code,
                "target": "admrul",
                "type": "JSON",
                "search": adm_search,
                "query": keyword.strip(),
                "display": 20,
            }
        )
        resp_a, st_a, raw_a_txt, err_http_a, url_a = http_get_safe_with_debug(LAW_SEARCH_URL, params=adm_params)
        if err_http_a or resp_a is None:
            logs.append(f"⚠️ 행정규칙 {adm_label} 검색 호출 실패: {err_http_a}")
            continue
        parsed_a, parse_err_a = safe_parse_json_or_xml(resp_a)
        if parse_err_a or not parsed_a:
            logs.append(f"⚠️ 행정규칙 {adm_label} 검색 파싱 실패: {mask_sensitive_text(parse_err_a)}")
            continue
        raw_a, _, struct_err_a = _extract_law_list_or_error(parsed_a, "admrul")
        if struct_err_a:
            logs.append(f"⚠️ {struct_err_a}")
            continue
        added_a, _ = _register_entries("admrul", raw_a)
        logs.append(f"✅ 행정규칙·고시 {adm_label} 검색: {added_a}건")

    # 우선순위 결합: 1) 화공안전 핵심 법령 → 2) 관련 고시 → 3) 기타 본문 일치 법령
    priority_candidates.sort(key=lambda x: (x[0], str(x[2].get("법령명한글", ""))))
    admrul_candidates.sort(key=lambda x: (x[0], str(x[2].get("행정규칙명", ""))))
    secondary_candidates.sort(key=lambda x: (x[0], str(x[2].get("법령명한글", ""))))

    merged_candidates = (
        [(t, e) for _, t, e in priority_candidates]
        + [(t, e) for _, t, e in admrul_candidates[:4]]
        + [(t, e) for _, t, e in secondary_candidates]
    )

    kw_tokens = [keyword.strip()] + [t for t in re.findall(r"[가-힣A-Za-z0-9-]{2,}", keyword) if t != keyword.strip()]
    selected_candidates = merged_candidates[:max_items]
    for idx, (api_target, entry) in enumerate(selected_candidates, start=1):
        name_field = "법령명한글" if api_target == "law" else "행정규칙명"
        id_field = "법령일련번호" if api_target == "law" else "행정규칙일련번호"
        law_id_field = "법령ID" if api_target == "law" else "행정규칙ID"
        title = str(entry.get(name_field, "")).strip()
        mst_id = str(entry.get(id_field, "")).strip()
        law_id = str(entry.get(law_id_field, "")).strip()
        category = str(
            entry.get("법령구분명")
            or entry.get("행정규칙종류")
            or ("법령" if api_target == "law" else "행정규칙/고시")
        ).strip()
        eff_date = format_yyyymmdd(entry.get("시행일자") or "")
        prom_date = format_yyyymmdd(entry.get("공포일자") or entry.get("발령일자") or "")
        prom_no = str(entry.get("공포번호") or entry.get("발령번호") or "").strip()
        prom_info = f"제{prom_no}호 ({prom_date})" if prom_no else prom_date
        rev_type = str(entry.get("제개정구분명") or "현행").strip()
        detail_link = str(entry.get("법령상세링크") or entry.get("행정규칙상세링크") or "").strip()
        web_link = _build_law_web_link(api_target, mst_id, title, detail_link)

        excerpt = "상세 원문은 아래 국가법령정보센터 원문 링크에서 직접 확인하세요."
        matched_annexes: List[Dict[str, str]] = []
        all_annexes: List[Dict[str, str]] = []

        if mst_id:
            if progress_callback:
                progress_callback(f"📄 법령 원문·별표 발췌 중 ({idx}/{len(selected_candidates)}): {title}")
            try:
                svc_params = {"OC": oc_code, "target": api_target, "type": "JSON"}
                if api_target == "law":
                    svc_params["MST"] = mst_id
                else:
                    svc_params["ID"] = mst_id
                detail_resp = http_get_with_retry(LAW_SERVICE_URL, params=svc_params)
                detail_parsed, detail_err = safe_parse_json_or_xml(detail_resp)
                if not detail_err and detail_parsed:
                    # 1) 법령/행정규칙 본문 내 `별표` → `별표단위` 파싱 (단일 dict / 복수 list 모두 지원)
                    matched_annexes, all_annexes = _extract_annexes_from_law_detail(
                        detail_parsed,
                        keywords=kw_tokens,
                    )

                    # 2) 조문 본문 키워드 발췌 + 별표 매칭 우선 안내
                    if api_target == "law":
                        _, matched_articles = _extract_relevant_articles_from_law_detail(
                            detail_parsed,
                            keywords=kw_tokens,
                            max_articles=4,
                            max_chars_per_article=450,
                        )
                        if matched_articles:
                            excerpt = matched_articles
                        elif matched_annexes:
                            # 조문 본문에 없어도 별표·서식에 키워드가 있으면 별표 발췌 내용을 우선 안내
                            annex_preview = "\n".join(
                                [f"- **{ax['label']}**: {ax['snippet']}" for ax in matched_annexes[:3]]
                            )
                            excerpt = (
                                f"📌 조문 본문보다 **별표·서식({len(matched_annexes)}건)**에서 '{keyword}' 내용이 확인되었습니다:\n\n"
                                f"{annex_preview}"
                            )
                        elif all_annexes:
                            excerpt = (
                                f"조문 본문 및 텍스트형 별표에서 '{keyword}' 직접 일치 구절이 확인되지 않았습니다. "
                                f"이미지형 별표일 수 있으므로 아래 **전체 별표·서식 목록({len(all_annexes)}건)**의 PDF/HWP 링크에서 직접 확인하세요."
                            )
                        else:
                            excerpt = f"조문 본문에서 '{keyword}' 직접 일치 구절이 확인되지 않았습니다. 원문 링크에서 별표·서식을 확인하세요."
                    else:
                        if matched_annexes:
                            annex_preview = "\n".join(
                                [f"- **{ax['label']}**: {ax['snippet']}" for ax in matched_annexes[:3]]
                            )
                            excerpt = f"📌 행정규칙 내 **별표·서식({len(matched_annexes)}건)**에서 '{keyword}' 내용이 확인되었습니다:\n\n{annex_preview}"
                        else:
                            admrul_body = detail_parsed.get("AdmRulService", detail_parsed)
                            flat_txt = re.sub(r"\s+", " ", str(admrul_body))
                            excerpt = flat_txt[:700] + ("..." if len(flat_txt) > 700 else "")
            except Exception as detail_exc:
                logs.append(f"⚠️ '{title}' 상세 조문·별표 발췌 생략: {mask_sensitive_text(detail_exc)}")

        items_out.append(
            {
                "id": f"{api_target}_{mst_id or idx}",
                "source": "국가법령정보센터",
                "title": title,
                "category": category,
                "effective_date": eff_date,
                "promulgation_info": prom_info,
                "rev_type": rev_type,
                "excerpt": excerpt,
                "link": web_link,
                "api_target": api_target,
                "mst_id": mst_id,
                "law_id": law_id,
                "matched_annexes": matched_annexes,
                "all_annexes": all_annexes,
            }
        )

    # 최종 결과가 0건인데 에러 디버그가 없다면, 0건 응답 원문 디버그를 반드시 노출
    if len(items_out) == 0 and not debug_records and captured_zero_debug:
        debug_records.extend(captured_zero_debug)

    return items_out, logs, errors, debug_records


def quick_search_kosha_guides(
    keyword: str,
    category: str = KOSHA_GUIDE_CATEGORY_CODE,
    progress_callback=None,
    max_items: int = 10,
) -> Tuple[List[Dict[str, Any]], List[str], List[str], List[Dict[str, Any]], int]:
    """
    [빠른 검색 - 공공데이터포털 KOSHA GUIDE 전용 API (category=7)]
    법령 조문 및 폐지 지침이 섞이지 않도록 KOSHA GUIDE 전용 카테고리(category="7")에서 현행 지침만 반환합니다.
    """
    items_out, logs, errors, debug_records, obsolete_filtered = _call_kosha_smart_search(
        keyword=keyword,
        max_items=max_items,
        category=KOSHA_GUIDE_CATEGORY_CODE,
        progress_callback=progress_callback,
    )
    if not items_out and obsolete_filtered > 0:
        logs.append(
            f"ℹ️ 검색된 KOSHA GUIDE 중 폐지 항목 {obsolete_filtered}건을 제외하여 현행 지침 0건"
        )
    elif not items_out:
        logs.append(f"ℹ️ KOSHA GUIDE API 조회 결과 0건 — 신규 산업안전포털({KOSHA_PORTAL_GUIDE_URL}) 직접 검색 참고")
    return items_out, logs, errors, debug_records, obsolete_filtered


def quick_search_public_sources(
    keyword: str,
    include_law: bool = True,
    include_byl: bool = True,
    include_kosha: bool = True,
    kosha_category: str = KOSHA_GUIDE_CATEGORY_CODE,
    progress_callback=None,
) -> Dict[str, Any]:
    """
    [빠른 검색 통합 실행기]
    선택된 공공 API(국가법령정보센터 법령 / 별표·서식 전용 / KOSHA 스마트검색)를 각각 독립된 예외 처리로 조회합니다.
    - 어느 한쪽 API가 실패(예: 별표·서식 미승인, KOSHA 오류)하더라도 나머지 조회 결과는 화면에 정상 출력됩니다.
    - KOSHA GUIDE에서 폐지된 항목은 자동 제외하며, 제외 건수(kosha_obsolete_filtered)를 함께 반환합니다.
    """
    all_items: List[Dict[str, Any]] = []
    all_logs: List[str] = []
    all_errors: List[str] = []
    all_debug: List[Dict[str, Any]] = []
    law_count = 0
    byl_count = 0
    kosha_count = 0
    kosha_obsolete_filtered = 0

    if include_law:
        try:
            law_items, law_logs, law_errs, law_debug = quick_search_public_laws(
                keyword=keyword, progress_callback=progress_callback
            )
            law_count = len(law_items)
            all_items.extend(law_items)
            all_logs.extend([mask_sensitive_text(x) for x in law_logs])
            all_errors.extend([mask_sensitive_text(x) for x in law_errs])
            all_debug.extend(law_debug)
        except Exception as law_exc:
            safe_msg = f"국가법령정보센터 조회 중 예기치 않은 오류: {mask_sensitive_text(law_exc)}"
            all_errors.append(safe_msg)
            all_logs.append(f"❌ {safe_msg}")

    if include_byl:
        try:
            byl_items, byl_logs, byl_errs, byl_debug = quick_search_public_annexes(
                keyword=keyword, progress_callback=progress_callback
            )
            byl_count = len(byl_items)
            all_items.extend(byl_items)
            all_logs.extend([mask_sensitive_text(x) for x in byl_logs])
            all_errors.extend([mask_sensitive_text(x) for x in byl_errs])
            all_debug.extend(byl_debug)
        except Exception as byl_exc:
            safe_msg = (
                "별표·서식 전용 검색은 open.law.go.kr API 신청에서 '별표·서식' 체크가 필요할 수 있습니다. "
                f"(상세: {mask_sensitive_text(byl_exc)})"
            )
            all_errors.append(safe_msg)
            all_logs.append(f"⚠️ {safe_msg}")

    if include_kosha:
        try:
            kosha_items, kosha_logs, kosha_errs, kosha_debug, obsolete_cnt = quick_search_kosha_guides(
                keyword=keyword,
                category=kosha_category,
                progress_callback=progress_callback,
            )
            kosha_count = len(kosha_items)
            kosha_obsolete_filtered = obsolete_cnt
            all_items.extend(kosha_items)
            all_logs.extend([mask_sensitive_text(x) for x in kosha_logs])
            all_errors.extend([mask_sensitive_text(x) for x in kosha_errs])
            all_debug.extend(kosha_debug)
        except Exception as kosha_exc:
            safe_msg = f"공공데이터포털 KOSHA API 조회 중 예기치 않은 오류: {mask_sensitive_text(kosha_exc)}"
            all_errors.append(safe_msg)
            all_logs.append(f"❌ {safe_msg}")

    return {
        "keyword": keyword,
        "items": all_items,
        "logs": all_logs,
        "errors": all_errors,
        "debug_records": all_debug,
        "law_count": law_count,
        "byl_count": byl_count,
        "kosha_count": kosha_count,
        "kosha_obsolete_filtered": kosha_obsolete_filtered,
        "include_law": include_law,
        "include_byl": include_byl,
        "include_kosha": include_kosha,
        "searched_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
    }


def summarize_quick_search_with_gemini(
    keyword: str,
    selected_items: List[Dict[str, Any]],
    model_name: str,
    max_retries: int = 4,
    base_delay: float = 2.5,
) -> str:
    """
    [선택적 AI 핵심 요약]
    사용자가 [선택 항목 AI 핵심 요약(Gemini)] 버튼을 눌렀을 때만 실행됩니다.
    전달받은 실제 공공 API 원문 항목(조문 + 별표·서식 발췌)만 근거로 요약하며, 429/503 자동 재시도를 포함합니다.
    """
    api_key = get_secret("GEMINI_API_KEY")
    genai.configure(api_key=api_key)

    summary_system_prompt = (
        "너는 산업안전지도사를 돕는 법규 원문 요약 서기다. "
        "반드시 사용자가 제공한 [조회된 공공데이터 원문]에 실제로 포함된 법령명, 조항 번호, 별표·서식 번호, 시행일, "
        "KOSHA Guide 번호 및 원문 내용만 사용하여 현장 핵심 요약을 마크다운으로 작성하라. "
        "원문에 없는 수치(규정량, 노출기준, 인화점 등)나 법 조항 번호는 절대 임의로 덧붙이지 말고, "
        "원문에 확인되지 않는 세부 기준은 '[국가법령정보센터 직접 검색 요망]'이라고 표기하라."
    )

    model = genai.GenerativeModel(
        model_name=model_name,
        system_instruction=summary_system_prompt,
        generation_config={"temperature": 0.0, "top_p": 0.85},
    )

    raw_blocks = []
    for idx, item in enumerate(selected_items, start=1):
        annex_lines = ""
        matched_annexes = item.get("matched_annexes") or []
        if matched_annexes:
            annex_lines = "\n- 일치 별표·서식:\n" + "\n".join(
                [f"  * {ax['label']}: {ax['snippet']}" for ax in matched_annexes[:4]]
            )
        raw_blocks.append(
            f"[{idx}] ({item['source']}) {item['title']}\n"
            f"- 구분: {item['category']} | 시행일: {item['effective_date']} | 공포/지침번호: {item['promulgation_info']}\n"
            f"- 발췌 원문:\n{item['excerpt']}{annex_lines}\n"
            f"- 원문 링크: {item['link']}"
        )

    user_prompt = (
        f"검색 키워드: {keyword}\n\n"
        f"[조회된 공공데이터 원문]\n"
        + "\n\n".join(raw_blocks)
        + "\n\n위 원문만을 근거로 다음 3가지를 모바일에서 보기 쉽게 간결히 정리해 주세요:\n"
        "1. 키워드 관련 핵심 적용 법령·지침 요약 (표)\n"
        "2. 원문에서 확인된 주요 조항·권고사항 핵심 포인트\n"
        "3. 현장에서 원문 직접 확인이 추가로 필요한 사항"
    )

    status_box = st.empty()
    last_err: Optional[Exception] = None

    for attempt in range(max_retries + 1):
        try:
            if attempt == 0:
                status_box.info(f"🤖 선택한 {len(selected_items)}개 공공데이터 원문을 Gemini로 핵심 요약 중입니다...")
            else:
                status_box.info(f"🔄 AI 서버 재연결 시도 중... ({attempt}/{max_retries}회차)")

            response = model.generate_content(user_prompt)
            summary_text = getattr(response, "text", None)
            if not summary_text or not summary_text.strip():
                raise ValueError("Gemini API가 빈 응답을 반환했습니다.")
            status_box.empty()
            return summary_text.strip()
        except Exception as err:
            last_err = err
            retryable, reason = is_retryable_gemini_error(err)
            if retryable and attempt < max_retries:
                wait_sec = base_delay * (2 ** attempt) + random.uniform(0.5, 1.5)
                status_box.warning(
                    f"⚠️ {reason} 발생! 약 {wait_sec:.1f}초 후 자동 재시도합니다... ({attempt + 1}/{max_retries})"
                )
                time.sleep(wait_sec)
                continue
            status_box.empty()
            if not retryable:
                raise RuntimeError(f"Gemini 요약 호출 오류(재시도 불가): {reason}") from err
            break

    raise RuntimeError(
        f"AI 서버 혼잡(429/503 등)으로 총 {max_retries + 1}회 시도했으나 실패했습니다. (마지막 오류: {last_err})"
    ) from last_err


# ------------------------------------------------------------------------------
# [블록 9-2] 원문 보관함(saved_regulations) 전체 원문 수집·포맷·검색 도우미
# 비유: 검색 결과에서 '원문 DB에 저장'을 누르면, 국가법령정보센터에 다시 들어가
#       요약본이 아닌 법령 전체 조문과 별표·서식 링크까지 1권의 책처럼 통째로 제본해
#       Neon DB에 넣어 두고, 보관함에서 인터넷 API 호출 없이 즉시 펼쳐 읽게 돕는 사서입니다.
# ------------------------------------------------------------------------------
def build_regulation_doc_key(item: Dict[str, Any]) -> str:
    """중복 저장 방지(UNIQUE doc_key)를 위한 안정적인 고유 식별키를 생성합니다."""
    api_target = str(item.get("api_target") or "").strip()
    law_id = str(item.get("law_id") or "").strip()
    mst_id = str(item.get("mst_id") or "").strip()
    byl_seq = str(item.get("byl_seq") or "").strip()
    guide_code = str(item.get("guide_code") or "").strip()

    if api_target in ("law", "admrul") and law_id:
        return f"{api_target}_id_{law_id}"
    if api_target in ("law", "admrul") and mst_id:
        return f"{api_target}_mst_{mst_id}"
    if api_target in ("licbyl", "admbyl") and byl_seq:
        return f"{api_target}_seq_{byl_seq}"
    if item.get("is_kosha_guide") and guide_code:
        return f"kosha_guide_{guide_code}"

    title_norm = re.sub(r"\s+", "", str(item.get("title") or ""))[:80]
    prom_norm = re.sub(r"\s+", "", str(item.get("promulgation_info") or ""))[:40]
    source_norm = re.sub(r"\s+", "", str(item.get("source") or "doc"))[:30]
    return f"{source_norm}_{title_norm}_{prom_norm}"


def _format_complete_law_full_text(
    detail_parsed: Dict[str, Any],
    api_target: str,
    item: Dict[str, Any],
) -> str:
    """
    lawService.do 응답(target=law 또는 target=admrul)에서
    전체 조문 텍스트(항·호·목 포함)와 전체 별표·서식 목록(PDF/HWP 링크 + 별표내용)을
    마크다운 전체 원문으로 깔끔하게 조립합니다.
    """
    title = str(item.get("title") or "").strip()
    eff_date = str(item.get("effective_date") or "").strip()
    prom_info = str(item.get("promulgation_info") or "").strip()
    web_link = str(item.get("link") or "").strip()

    lines: List[str] = [
        f"# {title}",
        f"- **출처:** {item.get('source', '국가법령정보센터')} | **구분:** {item.get('category', '-')}",
        f"- **시행일 / 발령일:** {eff_date} | **공포·발령번호:** {prom_info}",
        f"- **공식 원문 링크:** {web_link}",
        "",
    ]

    if api_target == "law":
        law_body = detail_parsed.get("법령", detail_parsed)
        if isinstance(law_body, dict):
            # 1) 개정이유 (있는 경우)
            reason_node = law_body.get("개정이유")
            rev_reason = ""
            if isinstance(reason_node, dict):
                rev_reason = _flatten_annex_content(reason_node.get("개정이유내용"))
            elif isinstance(reason_node, str):
                rev_reason = _strip_html_tags(reason_node)
            if rev_reason:
                lines.append("## 개정이유")
                lines.append(rev_reason)
                lines.append("")

            # 2) 전체 조문 원문 (조문번호·제목·본문·항·호·목 전부 수집)
            jomun_section = law_body.get("조문", {})
            jomun_units = ensure_list(jomun_section.get("조문단위") if isinstance(jomun_section, dict) else None)
            if jomun_units:
                lines.append("## 전체 조문 원문")
                lines.append("")
                for unit in jomun_units:
                    if not isinstance(unit, dict):
                        continue
                    art_no = str(unit.get("조문번호") or "").strip()
                    art_branch = str(unit.get("조문가지번호") or "").strip()
                    art_title = _strip_html_tags(str(unit.get("조문제목") or ""))
                    art_content = _clean_kosha_body_text(str(unit.get("조문내용") or ""))

                    no_label = f"제{art_no}조의{art_branch}" if (art_no and art_branch) else (f"제{art_no}조" if art_no else "")
                    if no_label:
                        header_str = f"### {no_label} ({art_title})" if art_title else f"### {no_label}"
                        lines.append(header_str)
                    elif art_title:
                        lines.append(f"### {art_title}")

                    if art_content:
                        lines.append(art_content)

                    for hang in ensure_list(unit.get("항")):
                        if isinstance(hang, dict):
                            h_txt = _clean_kosha_body_text(str(hang.get("항내용") or ""))
                            if h_txt:
                                lines.append(h_txt)
                            for ho in ensure_list(hang.get("호")):
                                if isinstance(ho, dict):
                                    ho_txt = _clean_kosha_body_text(str(ho.get("호내용") or ""))
                                    if ho_txt:
                                        lines.append(f"  {ho_txt}")
                                    for mok in ensure_list(ho.get("목")):
                                        if isinstance(mok, dict):
                                            m_txt = _clean_kosha_body_text(str(mok.get("목내용") or ""))
                                            if m_txt:
                                                lines.append(f"    {m_txt}")
                                        elif isinstance(mok, str) and mok.strip():
                                            lines.append(f"    {_clean_kosha_body_text(mok)}")
                                elif isinstance(ho, str) and ho.strip():
                                    lines.append(f"  {_clean_kosha_body_text(ho)}")
                        elif isinstance(hang, str) and hang.strip():
                            lines.append(_clean_kosha_body_text(hang))
                    lines.append("")
    else:
        # 행정규칙·고시(target=admrul) 전체 본문 추출
        adm_body = detail_parsed.get("AdmRulService") or detail_parsed.get("행정규칙") or detail_parsed
        if isinstance(adm_body, dict):
            lines.append("## 행정규칙·고시 전체 본문")
            lines.append("")
            clause_node = adm_body.get("조문내용")
            if clause_node:
                for raw_clause in ensure_list(clause_node):
                    c_txt = _clean_kosha_body_text(str(raw_clause))
                    if c_txt:
                        # 조문 시작 패턴(제1조, 제2조...)에 마크다운 헤더를 붙여 조문별 보기 지원
                        if re.match(r"^제\s*\d+\s*조", c_txt):
                            first_line = c_txt.splitlines()[0][:60]
                            lines.append(f"### {first_line}")
                        lines.append(c_txt)
                        lines.append("")
            else:
                # 조문내용 키가 없는 행정규칙 구조일 경우 텍스트 필드 전체를 정리해 저장
                for k, v in adm_body.items():
                    if k in ("별표", "행정규칙기본정보"):
                        continue
                    flat_v = _flatten_annex_content(v)
                    if flat_v:
                        lines.append(f"### {k}")
                        lines.append(flat_v)
                        lines.append("")

    # 3) 전체 별표·서식 목록 (PDF/HWP 링크 + 별표 텍스트 내용 전체)
    _, all_annexes_meta = _extract_annexes_from_law_detail(detail_parsed, keywords=[])
    container = (
        detail_parsed.get("법령")
        or detail_parsed.get("AdmRulService")
        or detail_parsed.get("행정규칙")
        or detail_parsed
    )
    annex_root = container.get("별표") if isinstance(container, dict) else None
    raw_units = ensure_list(annex_root.get("별표단위")) if isinstance(annex_root, dict) else ensure_list(annex_root)

    if all_annexes_meta:
        lines.append(f"## 별표·서식 목록 및 내용 ({len(all_annexes_meta)}건)")
        lines.append("")
        for idx, ax in enumerate(all_annexes_meta):
            link_parts = []
            if ax.get("pdf_link"):
                link_parts.append(f"[PDF 보기]({ax['pdf_link']})")
            if ax.get("hwp_link"):
                link_parts.append(f"[HWP 다운로드]({ax['hwp_link']})")
            link_str = " | ".join(link_parts) if link_parts else "파일 링크 없음"
            lines.append(f"### {ax['label']}")
            lines.append(f"- 파일 바로가기: {link_str}")
            if idx < len(raw_units) and isinstance(raw_units[idx], dict):
                ax_content = _flatten_annex_content(raw_units[idx].get("별표내용"))
                if ax_content:
                    lines.append(ax_content)
            lines.append("")

    return "\n".join(lines).strip()


def collect_full_regulation_text_for_save(item: Dict[str, Any]) -> str:
    """
    저장 버튼 클릭 시 항목 유형에 맞춰 실제 전체 원문 텍스트를 수집합니다.
    - 국가법령정보센터(law / admrul): lawService.do를 호출해 전체 조문 + 별표·서식(PDF/HWP 링크 포함) 전체 수집
    - KOSHA GUIDE: API에서 받아온 지침 본문 전체 텍스트 구성
    - 별표·서식 전용 검색(licbyl / admbyl): 별표 상세 정보 + PDF/HWP 링크 구성
    """
    api_target = str(item.get("api_target") or "").strip()
    mst_id = str(item.get("mst_id") or "").strip()
    oc_code = get_secret("LAW_API_OC")

    # 1) 국가법령정보센터 법령(lawService.do) / 행정규칙(admrulService.do 우선 + lawService.do 폴백) 실제 전체 원문 수집
    if api_target in ("law", "admrul") and mst_id and oc_code and "여기에_" not in oc_code:
        svc_params: Dict[str, Any] = {"OC": oc_code, "target": api_target, "type": "JSON"}
        if api_target == "law":
            svc_params["MST"] = mst_id
            endpoints = (LAW_SERVICE_URL,)
        else:
            svc_params["ID"] = mst_id
            endpoints = (ADMRUL_SERVICE_URL, LAW_SERVICE_URL)

        detail_parsed: Optional[Dict[str, Any]] = None
        last_err_msg = ""
        for ep_url in endpoints:
            try:
                detail_resp = http_get_with_retry(ep_url, params=svc_params, timeout=(5, 25))
                parsed_try, err_try = safe_parse_json_or_xml(detail_resp)
                if not err_try and parsed_try:
                    detail_parsed = parsed_try
                    break
                last_err_msg = str(err_try or "빈 응답")
            except Exception as ep_exc:
                last_err_msg = str(ep_exc)

        if not detail_parsed:
            ep_name = "admrulService.do" if api_target == "admrul" else "lawService.do"
            raise RuntimeError(f"상세 원문({ep_name}) 조회 실패: {mask_sensitive_text(last_err_msg)}")
        return _format_complete_law_full_text(detail_parsed, api_target=api_target, item=item)

    # 2) KOSHA GUIDE → API에서 받아온 본문 전체 텍스트 저장
    if item.get("is_kosha_guide"):
        pure_title = str(item.get("pure_title") or item.get("title") or "").strip()
        guide_code = str(item.get("guide_code") or "").strip()
        body_full = str(item.get("body_full") or "").strip()
        rel_kw = str(item.get("related_keywords") or "").strip()
        lines = [
            f"# {pure_title}",
            f"- **출처:** {item.get('source', 'KOSHA GUIDE (공공API)')} | **구분:** KOSHA GUIDE",
            f"- **지침코드:** {guide_code or '미표기'} | **제·개정일:** {item.get('effective_date', '-')}",
            f"- **신규 산업안전포털 검색:** {item.get('link', KOSHA_PORTAL_GUIDE_URL)}",
            "",
            "## KOSHA GUIDE 본문 전체",
            "",
            body_full or str(item.get("excerpt") or "본문 내용 없음"),
        ]
        if rel_kw:
            lines.extend(["", f"- **연관 키워드:** {rel_kw}"])
        return "\n".join(lines).strip()

    # 3) 별표·서식 전용 검색(licbyl / admbyl) 및 기타 항목
    lines = [
        f"# {item.get('title', '')}",
        f"- **출처:** {item.get('source', '-')} | **구분:** {item.get('category', '-')}",
        f"- **일자/번호:** {item.get('effective_date', '-')} / {item.get('promulgation_info', '-')}",
        f"- **원문 링크:** {item.get('link', '-')}",
        "",
        str(item.get("excerpt") or ""),
    ]
    return "\n".join(lines).strip()


# ------------------------------------------------------------------------------
# [블록 9-3] 주 1회(7일 주기) 법령·고시 개정 자동 점검 및 최신 원문 DB 갱신 엔진
# 비유: 보관함에 넣어 둔 법령집이 1주일 넘게 점검되지 않았으면 국가법령정보센터에
#       최신 시행일·공포일·일련번호를 조회해 "개정판이 나왔으니 갱신하세요" 딱지를 붙여주는 사서입니다.
# ------------------------------------------------------------------------------
WEEKLY_CHECK_INTERVAL_DAYS = 7


def is_regulation_check_overdue(last_checked_at: Any, days: int = WEEKLY_CHECK_INTERVAL_DAYS) -> bool:
    """last_checked_at이 비어 있거나 현재 시각 기준 지정 일수(기본 7일) 이상 지났으면 True를 반환합니다."""
    if not last_checked_at:
        return True
    try:
        dt_val: Optional[datetime] = None
        if isinstance(last_checked_at, datetime):
            dt_val = last_checked_at
        elif isinstance(last_checked_at, str):
            dt_val = datetime.fromisoformat(last_checked_at.replace("Z", "+00:00"))
        if dt_val is None:
            return True

        now_utc = datetime.now(timezone.utc)
        if dt_val.tzinfo is None:
            # Neon TIMESTAMP(tz 없음)는 기본적으로 UTC 기준 NOW()로 저장됨
            dt_val = dt_val.replace(tzinfo=timezone.utc)
        else:
            dt_val = dt_val.astimezone(timezone.utc)
        return (now_utc - dt_val) >= timedelta(days=days)
    except Exception:
        return True


def _infer_law_api_meta_from_saved_row(reg: Dict[str, Any]) -> Tuple[Optional[str], str, str]:
    """
    저장된 원문 1건에서 국가법령정보센터 점검용 (api_target, stored_law_id, stored_mst_id)를 추출합니다.
    - KOSHA GUIDE나 개별 별표 전용 항목(licbyl/admbyl)은 개정 비교 대상에서 제외(None 반환)합니다.
    """
    doc_key = str(reg.get("doc_key") or "").strip()
    source = str(reg.get("source") or "").strip()
    source_url = str(reg.get("source_url") or "").strip()
    group = classify_regulation_group(reg)

    if group == "KOSHA GUIDE" or "KOSHA" in source.upper():
        return None, "", ""
    if doc_key.startswith(("licbyl_", "admbyl_", "kosha_")):
        return None, "", ""

    api_target: Optional[str] = None
    if doc_key.startswith("admrul_") or group == "고시":
        api_target = "admrul"
    elif doc_key.startswith("law_") or group in ("법", "시행령", "시행규칙") or "국가법령정보센터" in source:
        api_target = "law"

    stored_law_id = ""
    stored_mst_id = ""
    m_id = re.match(r"^(?:law|admrul)_id_(\d+)$", doc_key)
    if m_id:
        stored_law_id = m_id.group(1)
    m_mst = re.match(r"^(?:law|admrul)_mst_(\d+)$", doc_key)
    if m_mst:
        stored_mst_id = m_mst.group(1)

    if not stored_mst_id and source_url:
        m_url_mst = re.search(r"(?:lsiSeq|admRulSeq|MST)=(\d+)", source_url, flags=re.IGNORECASE)
        if m_url_mst:
            stored_mst_id = m_url_mst.group(1)

    return api_target, stored_law_id, stored_mst_id


def _fetch_latest_law_meta(
    title: str,
    api_target: str,
    oc_code: str,
    stored_law_id: str = "",
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    국가법령정보센터 lawSearch.do를 호출해 특정 법령·행정규칙의 최신 현행 메타데이터
    (시행일자, 공포/발령일자, 공포/발령번호, 일련번호 MST 등)를 조회합니다.
    """
    clean_title = (title or "").strip()
    if not clean_title:
        return None, "법령명이 비어 있습니다."

    params = clean_request_params(
        {
            "OC": oc_code,
            "target": api_target,
            "type": "JSON",
            "search": 1,
            "query": clean_title,
            "display": 20,
        }
    )
    resp, _, _, http_err, _ = http_get_safe_with_debug(LAW_SEARCH_URL, params=params, timeout=(5, 15))
    if http_err or resp is None:
        return None, f"조회 실패: {mask_sensitive_text(http_err)}"

    parsed, parse_err = safe_parse_json_or_xml(resp)
    if parse_err or not parsed:
        return None, f"응답 파싱 실패: {mask_sensitive_text(parse_err)}"

    raw_list, _, struct_err = _extract_law_list_or_error(parsed, api_target)
    if struct_err:
        return None, mask_sensitive_text(struct_err)
    if not raw_list:
        return None, "국가법령정보센터에서 일치하는 최신 법령을 찾지 못했습니다."

    name_field = "법령명한글" if api_target == "law" else "행정규칙명"
    mst_field = "법령일련번호" if api_target == "law" else "행정규칙일련번호"
    id_field = "법령ID" if api_target == "law" else "행정규칙ID"
    norm_target_title = re.sub(r"\s+", "", clean_title)

    # 정확 매칭 후보 선정: 1) 법령ID 일치 → 2) 공백 제거 제목 완전 일치
    candidates: List[Tuple[int, str, str, Dict[str, Any]]] = []
    for entry in raw_list:
        if not isinstance(entry, dict):
            continue
        e_title = str(entry.get(name_field) or "").strip()
        e_id = str(entry.get(id_field) or "").strip()
        e_status = str(entry.get("현행연혁코드") or "").strip()
        e_eff = str(entry.get("시행일자") or "").strip()
        e_prom = str(entry.get("공포일자") or entry.get("발령일자") or "").strip()

        id_matched = bool(stored_law_id and e_id and e_id == stored_law_id)
        title_matched = bool(e_title and re.sub(r"\s+", "", e_title) == norm_target_title)
        if not id_matched and not title_matched:
            continue

        # 우선순위: 현행(0) > 시행예정(1) > 기타(2), ID 일치 가산점
        status_rank = 0 if e_status in ("현행", "") else (1 if "예정" in e_status else 2)
        match_rank = status_rank * 2 + (0 if id_matched else 1)
        candidates.append((match_rank, e_eff, e_prom, entry))

    if not candidates:
        return None, f"'{clean_title}'와 정확히 일치하는 현행 법령을 찾지 못했습니다."

    # match_rank가 낮고(현행+ID일치), 시행일·공포일이 최신인 항목 선택
    candidates.sort(key=lambda x: (x[0], -(int(re.sub(r"\D", "", x[1]) or "0")), -(int(re.sub(r"\D", "", x[2]) or "0"))))
    best = candidates[0][3]

    mst_id = str(best.get(mst_field) or "").strip()
    law_id = str(best.get(id_field) or "").strip()
    latest_title = str(best.get(name_field) or clean_title).strip()
    category = str(
        best.get("법령구분명")
        or best.get("행정규칙종류")
        or ("법령" if api_target == "law" else "행정규칙/고시")
    ).strip()
    eff_date = format_yyyymmdd(best.get("시행일자") or "")
    prom_date = format_yyyymmdd(best.get("공포일자") or best.get("발령일자") or "")
    prom_no = str(best.get("공포번호") or best.get("발령번호") or "").strip()
    prom_info = f"제{prom_no}호 ({prom_date})" if prom_no else prom_date
    rev_type = str(best.get("제개정구분명") or best.get("현행연혁코드") or "현행").strip()
    detail_link = str(best.get("법령상세링크") or best.get("행정규칙상세링크") or "").strip()
    web_link = _build_law_web_link(api_target, mst_id, latest_title, detail_link)

    return {
        "api_target": api_target,
        "mst_id": mst_id,
        "law_id": law_id,
        "title": latest_title,
        "category": category,
        "effective_date": eff_date,
        "prom_date": prom_date,
        "prom_no": prom_no,
        "promulgation_info": prom_info,
        "rev_type": rev_type,
        "link": web_link,
    }, None


def compare_saved_regulation_with_latest(
    reg: Dict[str, Any],
    latest_meta: Dict[str, Any],
) -> Tuple[bool, str]:
    """
    DB에 저장된 법령 메타정보와 국가법령정보센터 최신 메타정보를 비교해
    개정(업데이트 필요) 여부와 변경 요약 문구를 반환합니다.
    """
    stored_eff, stored_prom = extract_reg_dates(reg)
    if "(저장)" in stored_prom:
        stored_prom = ""

    stored_prom_text = str(reg.get("promulgation_info") or "")
    m_stored_no = re.search(r"제(\d+)호", stored_prom_text)
    stored_prom_no = m_stored_no.group(1) if m_stored_no else ""
    _, _, stored_mst_id = _infer_law_api_meta_from_saved_row(reg)

    latest_eff = str(latest_meta.get("effective_date") or "").strip()
    latest_prom = str(latest_meta.get("prom_date") or "").strip()
    latest_prom_no = str(latest_meta.get("prom_no") or "").strip()
    latest_mst_id = str(latest_meta.get("mst_id") or "").strip()
    rev_type = str(latest_meta.get("rev_type") or "개정").strip()

    def _is_valid_date(val: str) -> bool:
        return bool(re.match(r"^\d{4}-\d{2}-\d{2}$", val or ""))

    diffs: List[str] = []
    if _is_valid_date(stored_eff) and _is_valid_date(latest_eff) and stored_eff != latest_eff:
        diffs.append(f"시행일 변경({stored_eff} → {latest_eff})")
    if _is_valid_date(stored_prom) and _is_valid_date(latest_prom) and stored_prom != latest_prom:
        diffs.append(f"공포·발령일 변경({stored_prom} → {latest_prom})")
    if stored_prom_no and latest_prom_no and stored_prom_no != latest_prom_no:
        diffs.append(f"공포·발령번호 변경(제{stored_prom_no}호 → 제{latest_prom_no}호)")
    if stored_mst_id and latest_mst_id and stored_mst_id != latest_mst_id:
        diffs.append(f"법령일련번호 변경({stored_mst_id} → {latest_mst_id})")

    if diffs:
        notice = (
            f"최신 개정 감지 [{rev_type}]: "
            + ", ".join(diffs)
            + f" | 최신 기준: 시행일 {latest_eff}, {latest_meta.get('promulgation_info', '-')}"
        )
        return True, notice

    return False, ""


def check_saved_regulations_for_updates(
    force_all: bool = False,
    progress_callback=None,
) -> Dict[str, Any]:
    """
    Neon DB에 저장된 법령·고시 항목의 개정 여부를 국가법령정보센터 최신 데이터와 비교합니다.
    - force_all=False: last_checked_at이 NULL이거나 7일 이상 지난 항목만 점검 (주 1회 자동 점검)
    - force_all=True: [지금 개정 여부 확인] 버튼 클릭 시 모든 법령·고시 항목을 즉시 점검
    """
    oc_code = get_secret("LAW_API_OC")
    if not oc_code or "여기에_" in oc_code:
        return {
            "checked": 0,
            "updates_found": 0,
            "skipped": 0,
            "errors": ["`LAW_API_OC`가 설정되지 않아 국가법령정보센터 개정 점검을 수행할 수 없습니다."],
        }

    all_rows = fetch_saved_regulations(category_filter="전체", search_keyword="", limit=200)
    target_rows: List[Tuple[Dict[str, Any], str, str]] = []
    skipped = 0

    for reg in all_rows:
        api_target, stored_law_id, _ = _infer_law_api_meta_from_saved_row(reg)
        if not api_target:
            skipped += 1
            continue
        if not force_all and not is_regulation_check_overdue(reg.get("last_checked_at")):
            skipped += 1
            continue
        target_rows.append((reg, api_target, stored_law_id))

    checked = 0
    updates_found = 0
    errors: List[str] = []

    for idx, (reg, api_target, stored_law_id) in enumerate(target_rows, start=1):
        reg_id = int(reg["id"])
        title = str(reg.get("title") or "").strip()
        if progress_callback:
            progress_callback(f"🔍 개정 여부 확인 중 ({idx}/{len(target_rows)}): {title}")

        latest_meta, err_msg = _fetch_latest_law_meta(
            title=title,
            api_target=api_target,
            oc_code=oc_code,
            stored_law_id=stored_law_id,
        )
        if err_msg or not latest_meta:
            errors.append(f"{title}: {err_msg or '조회 실패'}")
            continue

        is_changed, notice = compare_saved_regulation_with_latest(reg, latest_meta)
        mark_regulation_check_result(reg_id, update_needed=is_changed, latest_notice=notice)
        checked += 1
        if is_changed:
            updates_found += 1

    return {
        "checked": checked,
        "updates_found": updates_found,
        "skipped": skipped,
        "errors": errors,
    }


def refresh_saved_regulation_from_api(reg: Dict[str, Any]) -> Tuple[int, int, str, bool]:
    """
    신법 DB(saved_regulations)에 저장된 법령·고시 1건을 최신 개정 원문으로 업데이트합니다.
    1) 최신 본문을 국가법령정보센터(lawService.do / admrulService.do)에서 확보
    2) 기존 신법 DB에 들어 있던 이전 원문과 메타데이터를 구법 DB(previous_regulations)로 자동 이관
    3) 최신 개정 원문으로 신법 DB를 업데이트 (기존 메모 유지, update_needed 초기화)
    반환값: (신법 DB 행 ID, 최신 원문 글자 수, 최신 시행일, 구법 DB 이관 여부)
    """
    oc_code = get_secret("LAW_API_OC")
    if not oc_code or "여기에_" in oc_code:
        raise RuntimeError("`LAW_API_OC`가 설정되지 않아 최신 원문을 갱신할 수 없습니다.")

    api_target, stored_law_id, _ = _infer_law_api_meta_from_saved_row(reg)
    if not api_target:
        raise RuntimeError("이 항목은 국가법령정보센터 자동 갱신 대상(법령·고시)이 아닙니다.")

    title = str(reg.get("title") or "").strip()
    latest_meta, err_msg = _fetch_latest_law_meta(
        title=title,
        api_target=api_target,
        oc_code=oc_code,
        stored_law_id=stored_law_id,
    )
    if err_msg or not latest_meta:
        raise RuntimeError(f"최신 법령 메타정보 조회 실패: {err_msg}")

    refresh_item: Dict[str, Any] = {
        "source": "국가법령정보센터",
        "title": latest_meta["title"],
        "category": latest_meta["category"],
        "effective_date": latest_meta["effective_date"],
        "promulgation_info": latest_meta["promulgation_info"],
        "rev_type": latest_meta["rev_type"],
        "link": latest_meta["link"],
        "api_target": api_target,
        "mst_id": latest_meta["mst_id"],
        "law_id": latest_meta["law_id"],
    }
    full_doc_text = collect_full_regulation_text_for_save(refresh_item)

    # [1단계] 기존 신법 DB에 저장되어 있던 원문과 메타데이터를 구법 DB(previous_regulations)로 먼저 이관
    archived_to_prev = False
    if str(reg.get("full_text") or "").strip():
        archive_current_regulation_to_previous_db(reg, reason="개정 업데이트 자동 이관")
        archived_to_prev = True

    # [2단계] 최신 개정 원문으로 신법 DB(saved_regulations) 업데이트
    prom_combined = (
        f"시행/일자: {latest_meta['effective_date']} | "
        f"번호: {latest_meta['promulgation_info']}"
    )
    existing_doc_key = str(reg.get("doc_key") or "").strip() or build_regulation_doc_key(refresh_item)
    saved_id, char_len = upsert_saved_regulation(
        source="국가법령정보센터",
        category=latest_meta["category"],
        doc_key=existing_doc_key,
        title=latest_meta["title"],
        promulgation_info=prom_combined,
        source_url=latest_meta["link"],
        full_text=full_doc_text,
        user_memo=str(reg.get("user_memo") or ""),
        mst=latest_meta["mst_id"],
        effective_date=latest_meta["effective_date"],
        promulgation_date=latest_meta.get("prom_date", ""),
        promulgation_no=latest_meta.get("prom_no", ""),
    )
    return saved_id, char_len, latest_meta["effective_date"], archived_to_prev


# ------------------------------------------------------------------------------
# [블록 9-4] 구법(연혁) 검색 + 신법 DB/구법 DB 기반 개정 전후 비교표 및 AI 분석 엔진
# 비유: 빠른 검색에서 구법(연혁)을 찾아 구법 DB에 넣어두거나 개정 업데이트 시 자동 이관된
#       구법 원문을 꺼내 신법 DB 원문과 조문별로 맞대어 비교표를 만들고 DB에 저장합니다.
# ------------------------------------------------------------------------------
NO_OLD_SOURCE_NOTICE = (
    "직전 차수 원문을 찾지 못했습니다. (원인: 연혁 미제공 또는 DB 이전 원문 없음)"
)
NO_PREVIOUS_DB_NOTICE = (
    "구법 DB에 저장된 이전 원문이 없습니다. '빠른 법령지침 검색 → 구법'에서 이전 차수를 먼저 저장하거나 "
    "개정 업데이트 시 자동 이관된 후 비교할 수 있습니다."
)


def _extract_mst_and_id_from_html_node(node: Any) -> Tuple[str, str, str]:
    """
    HTML 요소(<tr>, <li>, <a> 등)의 href, onclick, data-* 속성, hidden input 등에서
    법령일련번호(MST), 법령ID(law_id), 상세링크(href)를 추출합니다.
    """
    raw_html = str(node or "")
    mst_id = ""
    law_id = ""
    href_link = ""

    # 1) 태그 속성(href, onclick, data-*) 우선 검사
    try:
        tags = [node] + list(node.find_all(["a", "tr", "td", "input", "button", "span"]))
    except Exception:
        tags = []

    for tag in tags:
        attrs = getattr(tag, "attrs", None) or {}
        for attr_k, attr_v in attrs.items():
            k_low = str(attr_k).lower()
            v_str = " ".join(attr_v) if isinstance(attr_v, list) else str(attr_v or "")
            if not v_str:
                continue

            if k_low == "href" and not href_link:
                v_strip = v_str.strip()
                if v_strip and not v_strip.startswith("#") and not v_strip.lower().startswith("javascript:"):
                    href_link = v_strip

            if not mst_id:
                if k_low in ("data-mst", "data-seq", "data-lsiseq", "data-lawseq"):
                    m_d = re.search(r"(\d{4,10})", v_str)
                    if m_d:
                        mst_id = m_d.group(1)
                if not mst_id:
                    m_q = re.search(r"(?i)(?:MST|lsiSeq|lsi_seq|mstSeq)\s*=\s*['\"]?(\d{4,10})", v_str)
                    if m_q:
                        mst_id = m_q.group(1)
                if not mst_id:
                    m_js = re.search(
                        r"(?i)(?:lsInfoP|lsHstInfoP|lsHstInfo|openLaw|lawView|viewLaw|goDetail|fn_view|lsView)\s*\(\s*['\"]?(\d{4,10})['\"]?",
                        v_str,
                    )
                    if m_js:
                        mst_id = m_js.group(1)

            if not law_id:
                m_lid = re.search(r"(?i)(?:[?&](?:ID|lsId|ls_id|lawId)=|data-lawid=['\"]?)(\d{4,10})", v_str)
                if m_lid:
                    law_id = m_lid.group(1)

    # 2) 원문 HTML 문자열 전체에서 최종 보완 정규식 검색
    if not mst_id:
        m_raw = re.search(r"(?i)(?:MST|lsiSeq|lsi_seq|mstSeq)\s*=\s*['\"]?(\d{4,10})", raw_html)
        if not m_raw:
            m_raw = re.search(
                r"(?i)(?:lsInfoP|lsHstInfoP|lsHstInfo|openLaw|lawView|viewLaw|goDetail|fn_view|lsView)\s*\(\s*['\"]?(\d{4,10})['\"]?",
                raw_html,
            )
        if m_raw:
            mst_id = m_raw.group(1)

    if not law_id:
        m_rlid = re.search(r"(?i)[?&](?:ID|lsId|ls_id|lawId)=(\d{4,10})", raw_html)
        if m_rlid:
            law_id = m_rlid.group(1)

    return mst_id, law_id, href_link


def _normalize_html_date_token(raw_val: str) -> str:
    """'2024.07.01', '2024-07-01', '20240701' 등을 YYYYMMDD 숫자 문자열로 정규화합니다."""
    m = re.search(r"(19\d{2}|20\d{2})\s*[.\-/]?\s*(\d{1,2})\s*[.\-/]?\s*(\d{1,2})", str(raw_val or ""))
    if not m:
        return ""
    return f"{m.group(1)}{int(m.group(2)):02d}{int(m.group(3)):02d}"


def _parse_ls_history_html(raw_html: str) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """
    국가법령정보센터 `lawSearch.do?target=lsHistory&type=HTML` 응답 HTML에서
    연혁 목록(순번, 법령명, 소관부처, 제개정구분, 법령종류, 공포번호, 공포일자, 시행일자, MST)을 추출합니다.
    """
    if not raw_html or not raw_html.strip():
        return [], "연혁 HTML 응답 본문이 비어 있습니다."

    soup = BeautifulSoup(raw_html, "html.parser")
    results: List[Dict[str, Any]] = []
    seen_sigs = set()

    header_aliases = {
        "seq": ("순번", "번호", "no"),
        "title": ("법령명", "법령한글명", "제목", "행정규칙명"),
        "ministry": ("소관부처", "부처", "소관"),
        "rev_type": ("제개정구분", "제·개정구분", "개정구분", "제개정"),
        "kind": ("법령종류", "법령구분", "종류", "구분"),
        "prom_no": ("공포번호", "발령번호"),
        "prom_date": ("공포일자", "공포일", "발령일자", "발령일"),
        "eff_date": ("시행일자", "시행일"),
        "status": ("현행연혁", "현행여부", "상태", "연혁구분"),
    }

    # [1단계] HTML 테이블(<table> -> <tr>) 파싱
    for table in soup.find_all("table"):
        col_map: Dict[str, int] = {}
        rows = table.find_all("tr")
        for tr in rows:
            ths = tr.find_all("th")
            tds = tr.find_all("td")

            # 헤더 행 감지 (<th>로 구성된 행)
            if ths and not tds:
                for idx_h, th in enumerate(ths):
                    h_txt = re.sub(r"\s+", "", th.get_text(" ", strip=True)).lower()
                    for field_key, aliases in header_aliases.items():
                        if field_key not in col_map and any(al in h_txt for al in aliases):
                            col_map[field_key] = idx_h
                continue

            if not tds:
                continue

            cell_texts = [re.sub(r"\s+", " ", td.get_text(" ", strip=True)).strip() for td in tds]
            # 빈 행 또는 "검색 결과가 없습니다" 안내 행 제외
            joined_row_txt = " ".join(cell_texts)
            if not joined_row_txt or any(
                empty_kw in joined_row_txt for empty_kw in ("검색결과가 없습니다", "검색 결과가 없습니다", "조회된 데이터가 없습니다", "내역이 없습니다")
            ):
                continue

            # 첫 번째 td 행이 사실상 헤더 행(법령명/공포일자/시행일자)인 경우 매핑만 수행
            if not col_map and sum(1 for c in cell_texts if any(h in c for h in ("법령명", "공포일자", "시행일자", "공포번호"))) >= 2:
                for idx_h, c_txt in enumerate(cell_texts):
                    h_norm = re.sub(r"\s+", "", c_txt).lower()
                    for field_key, aliases in header_aliases.items():
                        if field_key not in col_map and any(al in h_norm for al in aliases):
                            col_map[field_key] = idx_h
                continue

            def _cell(field_key: str) -> str:
                pos = col_map.get(field_key)
                if pos is not None and 0 <= pos < len(cell_texts):
                    return cell_texts[pos]
                return ""

            mst_id, law_id, href_link = _extract_mst_and_id_from_html_node(tr)

            seq_no = _cell("seq")
            title = _cell("title")
            ministry = _cell("ministry")
            rev_type = _cell("rev_type")
            kind = _cell("kind")
            prom_no_raw = _cell("prom_no")
            prom_date_raw = _cell("prom_date")
            eff_date_raw = _cell("eff_date")
            status_raw = _cell("status")

            # col_map이 없거나 일부 컬럼이 비어 있을 때 링크/패턴 기반 보조 추론
            if not title:
                for td in tds:
                    a_tag = td.find("a")
                    if a_tag and a_tag.get_text(strip=True):
                        cand_t = re.sub(r"\s+", " ", a_tag.get_text(" ", strip=True)).strip()
                        if len(cand_t) >= 2 and not cand_t.isdigit():
                            title = cand_t
                            break
            if not title and len(cell_texts) >= 2:
                # 순번 다음 셀이 법령명인 표준 구조 폴백
                cand_t = cell_texts[1] if cell_texts[0].isdigit() else cell_texts[0]
                if len(cand_t) >= 2 and not re.match(r"^\d{4}[.\-/]\d{2}[.\-/]\d{2}$", cand_t):
                    title = cand_t

            if not title:
                continue

            # 날짜/번호 보조 추론 (헤더가 없었던 테이블 대비)
            if not prom_date_raw or not eff_date_raw:
                found_dates = [_normalize_html_date_token(c) for c in cell_texts if _normalize_html_date_token(c)]
                if len(found_dates) >= 2:
                    if not prom_date_raw:
                        prom_date_raw = found_dates[0]
                    if not eff_date_raw:
                        eff_date_raw = found_dates[1]
                elif len(found_dates) == 1 and not eff_date_raw:
                    eff_date_raw = found_dates[0]

            if not prom_no_raw:
                for c in cell_texts:
                    m_no = re.search(r"제\s*(\d+)\s*호", c)
                    if m_no:
                        prom_no_raw = m_no.group(1)
                        break

            if not kind:
                for c in cell_texts:
                    if any(k in c for k in ("법률", "대통령령", "총리령", "부령", "고시", "훈령", "예규")):
                        kind = c
                        break

            if not rev_type:
                for c in cell_texts:
                    if any(k in c for k in ("일부개정", "전부개정", "타법개정", "제정", "폐지")):
                        rev_type = c
                        break

            prom_no_clean = re.sub(r"[^0-9]", "", prom_no_raw) if prom_no_raw else ""
            prom_date_norm = _normalize_html_date_token(prom_date_raw)
            eff_date_norm = _normalize_html_date_token(eff_date_raw)

            # 제목 내부에 붙어 있는 '[시행 2024.07.01.] [법률 제...]' 꼬리표가 있으면 본문 정보 보완 후 제목 정리
            if not eff_date_norm:
                m_teff = re.search(r"시행\s*(19\d{2}|20\d{2})[.\-/](\d{1,2})[.\-/](\d{1,2})", title)
                if m_teff:
                    eff_date_norm = f"{m_teff.group(1)}{int(m_teff.group(2)):02d}{int(m_teff.group(3)):02d}"
            if not prom_no_clean:
                m_tno = re.search(r"제\s*(\d+)\s*호", title)
                if m_tno:
                    prom_no_clean = m_tno.group(1)

            status_code = status_raw or ("현행" if "[현행]" in joined_row_txt else ("시행예정" if "시행예정" in joined_row_txt else "연혁"))

            # 최소한 날짜/공포번호/MST 중 하나가 있어야 유효한 연혁 행으로 인정 (내비게이션/배너 테이블 배제)
            if not (mst_id or eff_date_norm or prom_date_norm or prom_no_clean):
                continue

            sig = (mst_id or "", re.sub(r"\s+", "", title), eff_date_norm, prom_date_norm, prom_no_clean)
            if sig in seen_sigs:
                continue
            seen_sigs.add(sig)

            results.append(
                {
                    "순번": seq_no or str(len(results) + 1),
                    "법령명한글": title,
                    "법령일련번호": mst_id,
                    "법령ID": law_id,
                    "소관부처명": ministry,
                    "제개정구분명": rev_type or "연혁",
                    "법령구분명": kind or "법령",
                    "공포번호": prom_no_clean,
                    "공포일자": prom_date_norm,
                    "시행일자": eff_date_norm,
                    "현행연혁코드": status_code,
                    "법령상세링크": href_link,
                }
            )

    # [2단계] 테이블에서 못 찾았을 경우: <li>/<div> 연혁 목록 블록의 <a> 링크 보조 파싱
    if not results:
        for block in soup.find_all(["li", "div"]):
            a_tag = block.find("a")
            if not a_tag:
                continue
            mst_id, law_id, href_link = _extract_mst_and_id_from_html_node(block)
            if not mst_id:
                continue
            title = re.sub(r"\s+", " ", a_tag.get_text(" ", strip=True)).strip()
            if not title or len(title) < 2:
                continue
            blk_txt = re.sub(r"\s+", " ", block.get_text(" ", strip=True)).strip()
            dates = re.findall(r"(?:19|20)\d{2}[.\-/]\d{1,2}[.\-/]\d{1,2}", blk_txt)
            prom_date_norm = _normalize_html_date_token(dates[0]) if len(dates) >= 1 else ""
            eff_date_norm = _normalize_html_date_token(dates[1]) if len(dates) >= 2 else prom_date_norm
            m_no = re.search(r"제\s*(\d+)\s*호", blk_txt)
            prom_no_clean = m_no.group(1) if m_no else ""
            sig = (mst_id, re.sub(r"\s+", "", title), eff_date_norm, prom_date_norm, prom_no_clean)
            if sig in seen_sigs:
                continue
            seen_sigs.add(sig)
            results.append(
                {
                    "순번": str(len(results) + 1),
                    "법령명한글": title,
                    "법령일련번호": mst_id,
                    "법령ID": law_id,
                    "소관부처명": "",
                    "제개정구분명": "연혁",
                    "법령구분명": "법령",
                    "공포번호": prom_no_clean,
                    "공포일자": prom_date_norm,
                    "시행일자": eff_date_norm,
                    "현행연혁코드": "연혁",
                    "법령상세링크": href_link,
                }
            )

    if not results:
        plain_txt = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
        if any(err_kw in plain_txt for err_kw in ("미승인", "등록되지 않은", "잘못된 요청", "접근이 차단", "오류가 발생", "인증키")):
            return [], mask_sensitive_text(f"국가법령정보센터 연혁(HTML) 오류 응답: {plain_txt[:180]}")

    return results, None


def _parse_ls_history_response(
    resp: requests.Response,
    raw_text: str,
) -> Tuple[List[Dict[str, Any]], str, Optional[str]]:
    """
    target=lsHistory 응답을 HTML / JSON / XML 어떤 형식으로 오든 자동으로 판별해 파싱합니다.
    반환값: (연혁 항목 리스트, 파싱 형식 'HTML'|'JSON/XML', 오류 메시지 또는 None)
    """
    stripped = (raw_text or getattr(resp, "text", "") or "").strip()
    lower_head = stripped[:400].lower()

    # 1) JSON 또는 XML 응답이면 기존 파서로 폴백 처리
    is_json_or_xml = (
        stripped.startswith("{")
        or stripped.startswith("[")
        or stripped.startswith("<?xml")
        or any(tag in lower_head for tag in ("<lawsearch", "<lshistorysearch", "<lawhistorysearch"))
    )
    if is_json_or_xml:
        parsed, parse_err = safe_parse_json_or_xml(resp)
        if not parse_err and parsed:
            items, _, struct_err = _extract_law_list_or_error(parsed, "lsHistory")
            if not struct_err:
                return items, "JSON/XML", None

    # 2) HTML 응답 파싱 (lsHistory type=HTML 표준 경로)
    html_items, html_err = _parse_ls_history_html(stripped)
    return html_items, "HTML", html_err


def _resolve_mst_for_history_item(item: Dict[str, Any]) -> str:
    """
    HTML 연혁 행에서 MST가 직접 추출되지 않은 경우, 법령명·시행일·공포번호를 기준으로
    lawSearch.do(target=law, nw=1,2)에서 해당 차수의 MST를 보조 조회합니다.
    """
    existing_mst = str(item.get("mst_id") or "").strip()
    if existing_mst:
        return existing_mst

    oc_code = get_secret("LAW_API_OC")
    title = str(item.get("title") or "").strip()
    if not oc_code or "여기에_" in oc_code or not title:
        return ""

    target_eff = re.sub(r"\D", "", str(item.get("effective_date") or ""))
    target_prom = re.sub(r"\D", "", str(item.get("promulgation_date") or ""))
    target_no = re.sub(r"\D", "", str(item.get("promulgation_no") or ""))
    norm_title = re.sub(r"\s+", "", title)

    params = clean_request_params(
        {
            "OC": oc_code,
            "target": "law",
            "type": "JSON",
            "search": 1,
            "query": title,
            "nw": "1,2",
            "display": 50,
            "efYd": f"{target_eff}~{target_eff}" if len(target_eff) == 8 else "",
        }
    )
    resp, _, _, http_err, _ = http_get_safe_with_debug(LAW_SEARCH_URL, params=params, timeout=(5, 15))
    if http_err or resp is None:
        return ""
    parsed, parse_err = safe_parse_json_or_xml(resp)
    if parse_err or not parsed:
        return ""
    raw_list, _, struct_err = _extract_law_list_or_error(parsed, "law")
    if struct_err or not raw_list:
        return ""

    for entry in raw_list:
        if not isinstance(entry, dict):
            continue
        e_title = re.sub(r"\s+", "", str(entry.get("법령명한글") or ""))
        e_mst = str(entry.get("법령일련번호") or "").strip()
        e_eff = re.sub(r"\D", "", str(entry.get("시행일자") or ""))
        e_prom = re.sub(r"\D", "", str(entry.get("공포일자") or ""))
        e_no = re.sub(r"\D", "", str(entry.get("공포번호") or ""))
        if not e_mst or e_title != norm_title:
            continue
        if (target_no and e_no == target_no) or (target_eff and e_eff == target_eff) or (target_prom and e_prom == target_prom):
            return e_mst
    return ""


def quick_search_previous_laws(
    keyword: str,
    progress_callback=None,
    max_items: int = 100,
    page: int = 1,
) -> Dict[str, Any]:
    """
    [빠른 검색 - 구법(연혁/이전 법령) 전용 조회]
    1) `target=lsHistory&type=HTML&query={법령명}&display=100&page={page}`로 연혁 목록을 조회하고
       HTML 테이블 파서(JSON/XML 폴백 포함)로 순번·법령명·소관부처·제개정구분·법령종류·공포번호·공포일자·시행일자·MST를 추출합니다.
    2) 보조로 `target=law&nw=2` 및 `target=admrul&nw=2`(고시·훈령·예규 연혁)도 함께 조회합니다.
    """
    oc_code = get_secret("LAW_API_OC")
    logs: List[str] = []
    errors: List[str] = []
    debug_records: List[Dict[str, Any]] = []
    items_out: List[Dict[str, Any]] = []

    if not oc_code or "여기에_" in oc_code:
        msg = "국가법령정보센터 API 키(`LAW_API_OC`)가 설정되지 않아 구법(연혁) 조회를 수행할 수 없습니다."
        errors.append(msg)
        return {
            "mode": "previous",
            "keyword": keyword,
            "items": [],
            "logs": [f"⚠️ {msg}"],
            "errors": errors,
            "debug_records": [],
            "searched_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
        }

    clean_kw = keyword.strip()
    seen_keys = set()

    query_plans: List[Tuple[str, str, Dict[str, Any]]] = [
        (
            "law",
            "lsHistory",
            {
                "OC": oc_code,
                "target": "lsHistory",
                "type": "HTML",
                "query": clean_kw,
                "display": 100,
                "page": max(1, int(page)),
            },
        ),
        (
            "law",
            "law",
            {
                "OC": oc_code,
                "target": "law",
                "type": "JSON",
                "search": 1,
                "query": clean_kw,
                "nw": "2",
                "display": 50,
                "page": max(1, int(page)),
            },
        ),
        (
            "admrul",
            "admrul",
            {
                "OC": oc_code,
                "target": "admrul",
                "type": "JSON",
                "search": 1,
                "query": clean_kw,
                "nw": "2",
                "display": 30,
                "page": max(1, int(page)),
            },
        ),
    ]

    for api_target, parse_target, raw_params in query_plans:
        if progress_callback:
            lbl = (
                "법령 연혁(lsHistory · HTML)"
                if parse_target == "lsHistory"
                else ("법령 연혁(nw=2)" if api_target == "law" else "행정규칙·고시 연혁(nw=2)")
            )
            progress_callback(f"🕰️ 국가법령정보센터 {lbl} 조회 중: '{clean_kw}'")

        params = clean_request_params(raw_params)
        resp, st_code, raw_txt, http_err, final_url = http_get_safe_with_debug(LAW_SEARCH_URL, params=params, timeout=(5, 18))
        if http_err or resp is None:
            logs.append(f"⚠️ {parse_target} 연혁 호출 실패: {http_err}")
            debug_records.append(build_debug_record(f"국가법령정보센터 ({parse_target})", final_url, params, st_code, raw_txt, str(http_err)))
            continue

        if parse_target == "lsHistory":
            raw_list, fmt_used, parse_err = _parse_ls_history_response(resp, raw_txt)
            if parse_err:
                logs.append(f"⚠️ lsHistory 연혁({fmt_used}) 오류: {parse_err}")
                debug_records.append(build_debug_record(f"국가법령정보센터 (lsHistory · {fmt_used})", final_url, params, st_code, raw_txt, parse_err))
                continue
            if not raw_list:
                logs.append(f"ℹ️ lsHistory 연혁({fmt_used}) 파싱 결과 0건 (HTTP {st_code})")
                debug_records.append(build_debug_record(f"국가법령정보센터 (lsHistory · {fmt_used})", final_url, params, st_code, raw_txt, "파싱된 연혁 항목 0건"))
                continue
        else:
            fmt_used = "JSON/XML"
            parsed, parse_err = safe_parse_json_or_xml(resp)
            if parse_err or not parsed:
                logs.append(f"⚠️ {parse_target} 연혁 파싱 실패: {mask_sensitive_text(parse_err)}")
                debug_records.append(build_debug_record(f"국가법령정보센터 ({parse_target})", final_url, params, st_code, raw_txt, str(parse_err)))
                continue
            raw_list, _, struct_err = _extract_law_list_or_error(parsed, parse_target)
            if struct_err:
                logs.append(f"⚠️ {parse_target} 연혁 오류: {struct_err}")
                debug_records.append(build_debug_record(f"국가법령정보센터 ({parse_target})", final_url, params, st_code, raw_txt, struct_err))
                continue

        name_field = "법령명한글" if api_target == "law" else "행정규칙명"
        mst_field = "법령일련번호" if api_target == "law" else "행정규칙일련번호"
        id_field = "법령ID" if api_target == "law" else "행정규칙ID"

        added_here = 0
        mst_found_here = 0
        mst_missing_here = 0

        for entry in raw_list:
            if not isinstance(entry, dict):
                continue
            title = str(entry.get(name_field) or entry.get("법령명") or "").strip()
            mst_id = str(entry.get(mst_field) or entry.get("MST") or "").strip()
            law_id = str(entry.get(id_field) or "").strip()
            status_code = str(entry.get("현행연혁코드") or "연혁").strip()
            if not title:
                continue
            if "예정" in status_code:
                continue

            eff_date = format_yyyymmdd(entry.get("시행일자") or "")
            prom_date = format_yyyymmdd(entry.get("공포일자") or entry.get("발령일자") or "")
            prom_no = str(entry.get("공포번호") or entry.get("발령번호") or "").strip()

            # MST가 있으면 (api_target, mst_id)로, MST가 없으면 (api_target, title, eff_date, prom_no)로 중복 제거
            dedup = (api_target, "mst", mst_id) if mst_id else (api_target, "meta", re.sub(r"\s+", "", title), eff_date, prom_no)
            if dedup in seen_keys:
                continue
            seen_keys.add(dedup)

            category = str(
                entry.get("법령구분명")
                or entry.get("행정규칙종류")
                or ("법령" if api_target == "law" else "행정규칙/고시")
            ).strip()
            ministry = str(entry.get("소관부처명") or "").strip()
            seq_no = str(entry.get("순번") or "").strip()
            prom_info = f"제{prom_no}호 ({prom_date})" if prom_no else prom_date
            rev_type = str(entry.get("제개정구분명") or status_code or "연혁").strip()
            detail_link = str(entry.get("법령상세링크") or entry.get("행정규칙상세링크") or "").strip()
            web_link = _build_law_web_link(api_target, mst_id, title, detail_link)

            if mst_id:
                mst_found_here += 1
            else:
                mst_missing_here += 1

            items_out.append(
                {
                    "id": f"prev_{api_target}_{mst_id or f'{len(items_out) + 1}_{prom_no or eff_date}'}",
                    "seq_no": seq_no or str(len(items_out) + 1),
                    "source": "국가법령정보센터(연혁)",
                    "title": title,
                    "ministry": ministry or "-",
                    "category": category,
                    "effective_date": eff_date,
                    "promulgation_date": prom_date,
                    "promulgation_no": prom_no,
                    "promulgation_info": prom_info,
                    "rev_type": rev_type,
                    "status_code": status_code,
                    "link": web_link,
                    "api_target": api_target,
                    "mst_id": mst_id,
                    "law_id": law_id,
                }
            )
            added_here += 1

        logs.append(
            f"✅ {parse_target} 연혁 조회({fmt_used}): 총 {len(raw_list)}건 파싱 · 신규 {added_here}건 반영 "
            f"(MST 추출: {mst_found_here}건 / 미추출: {mst_missing_here}건)"
        )

    # 최신순/공포일순 정렬 (검색어와 법령명이 정확히 일치하는 항목 우선 → 공포일자 DESC → 시행일자 DESC)
    norm_kw = re.sub(r"\s+", "", clean_kw)
    items_out.sort(
        key=lambda it: (
            0 if re.sub(r"\s+", "", it["title"]) == norm_kw else 1,
            -(int(re.sub(r"\D", "", it.get("promulgation_date") or "") or "0")),
            -(int(re.sub(r"\D", "", it.get("effective_date") or "") or "0")),
            -(int(re.sub(r"\D", "", it.get("mst_id") or "") or "0")),
        )
    )
    items_out = items_out[:max_items]

    return {
        "mode": "previous",
        "keyword": clean_kw,
        "items": items_out,
        "logs": logs,
        "errors": errors,
        "debug_records": debug_records,
        "searched_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
    }

AMENDMENT_ANALYSIS_SYSTEM_INSTRUCTION = """너는 산업안전지도사의 법령 개정 검토를 보좌하는 전문 법규 분석 서기다.
반드시 제공된 신·구법 원문 및 대비표에 명시된 내용만 근거로 작성하고, 원문에 없는 조문·수치·해석은 절대 추측하거나 추가하지 말 것.

[출력 형식 (마크다운)]
### 1. 핵심 변경 요약
- 이번 개정의 핵심 골자를 2~4개 불릿으로 간결하게 정리 (확인된 조문번호/별표번호 명시)

### 2. 적용 대상·기준·기한 등 주요 변화
- 적용 대상, 수치·규정량·설비기준, 신고·제출·점검 기한, 행정처분/벌칙 등 신·구법 대비표에서 확인된 변화만 항목별로 정리
- 대비표에 해당 변화가 없으면 억지로 지어내지 말고 "제공된 신·구법 대비표에서 해당 변경사항 미확인"으로 표기

### 3. 현장 확인 포인트
- 사업장·현장 점검 시 이 개정 조문/별표에 맞춰 실무자가 즉시 확인해야 할 체크 항목 3~5개 (근거 조문번호 함께 표기)

[엄격 규칙]
- 제공된 신·구법 원문 및 대비표에 명시된 내용만 근거로 작성하고, 원문에 없는 조문·수치·해석은 절대 추측하거나 추가하지 말 것.
- 스마트폰 화면에서도 읽기 편하게 간결한 문장으로 작성할 것."""


def _select_immediate_previous_revision(
    raw_entries: List[Dict[str, Any]],
    api_target: str,
    title: str,
    current_mst_id: str = "",
    current_eff_date: str = "",
    stored_law_id: str = "",
) -> Optional[Dict[str, Any]]:
    """
    연혁·검색 결과 목록(raw_entries)에서 최신 차수(current_mst_id) 바로 직전 차수의
    법령·행정규칙 메타정보를 추출합니다. (순수 함수로 단위 테스트 가능)
    """
    clean_title = (title or "").strip()
    if not clean_title or not raw_entries:
        return None

    name_field = "법령명한글" if api_target == "law" else "행정규칙명"
    mst_field = "법령일련번호" if api_target == "law" else "행정규칙일련번호"
    id_field = "법령ID" if api_target == "law" else "행정규칙ID"
    norm_target_title = re.sub(r"\s+", "", clean_title)
    cur_eff_digits = int(re.sub(r"\D", "", current_eff_date or "") or "99999999")
    cur_mst_num = int(re.sub(r"\D", "", current_mst_id or "") or "0")

    seen_msts = set()
    candidates: List[Tuple[int, int, int, int, Dict[str, Any]]] = []
    for entry in raw_entries:
        if not isinstance(entry, dict):
            continue
        e_title = str(entry.get(name_field) or entry.get("법령명") or entry.get("행정규칙명") or "").strip()
        e_id = str(entry.get(id_field) or entry.get("법령ID") or entry.get("행정규칙ID") or "").strip()
        e_mst = str(entry.get(mst_field) or entry.get("MST") or entry.get("일련번호") or "").strip()
        if not e_mst or (current_mst_id and e_mst == current_mst_id) or e_mst in seen_msts:
            continue

        id_matched = bool(stored_law_id and e_id and e_id == stored_law_id)
        title_matched = bool(e_title and re.sub(r"\s+", "", e_title) == norm_target_title)
        if not id_matched and not title_matched:
            continue

        e_eff_digits = int(re.sub(r"\D", "", str(entry.get("시행일자") or "")) or "0")
        e_prom_digits = int(re.sub(r"\D", "", str(entry.get("공포일자") or entry.get("발령일자") or "")) or "0")
        e_mst_num = int(re.sub(r"\D", "", e_mst) or "0")
        e_status = str(entry.get("현행연혁코드") or "").strip()

        # 현재 최신본보다 미래(시행예정)는 직전 차수 후보에서 제외
        if "예정" in e_status:
            continue
        if cur_eff_digits < 99999999 and e_eff_digits > cur_eff_digits:
            continue
        # 시행일이 같고 일련번호가 최신본보다 더 크면(신규 개정분) 제외
        if cur_eff_digits < 99999999 and e_eff_digits == cur_eff_digits and cur_mst_num > 0 and e_mst_num >= cur_mst_num:
            continue

        seen_msts.add(e_mst)
        is_hist_rank = 0 if e_status == "연혁" else 1
        candidates.append((is_hist_rank, -e_eff_digits, -e_prom_digits, -e_mst_num, entry))

    if not candidates:
        return None

    # 직전 차수 = 시행일·공포일·일련번호가 현재보다 이전이면서 가장 최근인 항목
    candidates.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
    best = candidates[0][4]

    mst_id = str(best.get(mst_field) or best.get("MST") or best.get("일련번호") or "").strip()
    law_id = str(best.get(id_field) or best.get("법령ID") or best.get("행정규칙ID") or "").strip()
    prev_title = str(best.get(name_field) or best.get("법령명") or clean_title).strip()
    category = str(
        best.get("법령구분명")
        or best.get("행정규칙종류")
        or ("법령" if api_target == "law" else "행정규칙/고시")
    ).strip()
    eff_date = format_yyyymmdd(best.get("시행일자") or "")
    prom_date = format_yyyymmdd(best.get("공포일자") or best.get("발령일자") or "")
    prom_no = str(best.get("공포번호") or best.get("발령번호") or "").strip()
    prom_info = f"제{prom_no}호 ({prom_date})" if prom_no else prom_date
    rev_type = str(best.get("제개정구분명") or best.get("현행연혁코드") or "연혁").strip()
    detail_link = str(best.get("법령상세링크") or best.get("행정규칙상세링크") or "").strip()
    web_link = _build_law_web_link(api_target, mst_id, prev_title, detail_link)

    return {
        "api_target": api_target,
        "mst_id": mst_id,
        "law_id": law_id,
        "title": prev_title,
        "category": category,
        "effective_date": eff_date,
        "prom_date": prom_date,
        "prom_no": prom_no,
        "promulgation_info": prom_info,
        "rev_type": rev_type,
        "link": web_link,
    }


def _fetch_previous_law_history_meta(
    title: str,
    api_target: str,
    oc_code: str,
    current_mst_id: str = "",
    current_eff_date: str = "",
    stored_law_id: str = "",
) -> Optional[Dict[str, Any]]:
    """
    법령·행정규칙 유형별 국가법령정보센터 연혁 목록에서 최신 차수 바로 직전 차수(MST/일련번호)를 조회합니다.
    - 법·시행령·시행규칙(target=law): target=lsHistory 우선 조회 → target=law(nw=2 / nw=1,2) 보조 조회
    - 고시·훈령·예규(target=admrul): target=admrul(nw=2 / nw=1,2 / 전체 이력) 순차 조회
    """
    clean_title = (title or "").strip()
    if not clean_title:
        return None

    if api_target == "law":
        query_plans: List[Tuple[str, Dict[str, Any]]] = [
            (
                "lsHistory",
                {"OC": oc_code, "target": "lsHistory", "type": "HTML", "query": clean_title, "display": 100, "page": 1},
            ),
        ]
        if stored_law_id:
            query_plans.append(
                (
                    "lsHistory",
                    {"OC": oc_code, "target": "lsHistory", "type": "HTML", "ID": stored_law_id, "display": 100, "page": 1},
                )
            )
        query_plans.extend(
            [
                (
                    "law",
                    {"OC": oc_code, "target": "law", "type": "JSON", "search": 1, "query": clean_title, "nw": "2", "display": 50},
                ),
                (
                    "law",
                    {"OC": oc_code, "target": "law", "type": "JSON", "search": 1, "query": clean_title, "nw": "1,2", "display": 50},
                ),
            ]
        )
    else:
        # 고시·훈령·예규 등 행정규칙(target=admrul) 연혁 및 일련번호 이력 탐색
        query_plans = [
            (
                "admrul",
                {"OC": oc_code, "target": "admrul", "type": "JSON", "search": 1, "query": clean_title, "nw": "2", "display": 50},
            ),
            (
                "admrul",
                {"OC": oc_code, "target": "admrul", "type": "JSON", "search": 1, "query": clean_title, "nw": "1,2", "display": 50},
            ),
            (
                "admrul",
                {"OC": oc_code, "target": "admrul", "type": "JSON", "search": 1, "query": clean_title, "display": 50},
            ),
        ]

    collected_entries: List[Dict[str, Any]] = []
    for parse_target, raw_params in query_plans:
        params = clean_request_params(raw_params)
        resp, _, raw_txt, http_err, _ = http_get_safe_with_debug(LAW_SEARCH_URL, params=params, timeout=(5, 15))
        if http_err or resp is None:
            continue
        if parse_target == "lsHistory":
            found_list, _, struct_err = _parse_ls_history_response(resp, raw_txt)
        else:
            parsed, parse_err = safe_parse_json_or_xml(resp)
            if parse_err or not parsed:
                continue
            found_list, _, struct_err = _extract_law_list_or_error(parsed, parse_target)
        if not struct_err and found_list:
            collected_entries.extend(found_list)
            # 이미 직전 차수 후보를 확보했으면 불필요한 추가 API 호출 중단
            matched_prev = _select_immediate_previous_revision(
                raw_entries=collected_entries,
                api_target=api_target,
                title=clean_title,
                current_mst_id=current_mst_id,
                current_eff_date=current_eff_date,
                stored_law_id=stored_law_id,
            )
            if matched_prev:
                return matched_prev

    return _select_immediate_previous_revision(
        raw_entries=collected_entries,
        api_target=api_target,
        title=clean_title,
        current_mst_id=current_mst_id,
        current_eff_date=current_eff_date,
        stored_law_id=stored_law_id,
    )


def _fetch_full_text_for_law_meta(meta: Dict[str, Any]) -> str:
    """법령·행정규칙 메타 dict로 lawService.do 전체 원문을 수집합니다."""
    item = {
        "source": "국가법령정보센터",
        "title": meta["title"],
        "category": meta["category"],
        "effective_date": meta["effective_date"],
        "promulgation_info": meta["promulgation_info"],
        "rev_type": meta["rev_type"],
        "link": meta["link"],
        "api_target": meta["api_target"],
        "mst_id": meta["mst_id"],
        "law_id": meta["law_id"],
    }
    return collect_full_regulation_text_for_save(item)


def fetch_old_and_new_regulation_texts(
    reg: Dict[str, Any],
    progress_callback=None,
) -> Dict[str, Any]:
    """
    선택된 법령·고시 항목의 신·구법 원문 텍스트를 확보합니다.
    1) DB 저장 원문이 구법이고 API에 최신 개정본이 있으면: [구법=DB 저장본] vs [신법=API 최신본]
    2) DB 저장 원문이 이미 최신본이거나 비어 있으면: 국가법령정보센터 연혁 목록에서 직전 차수 원문을 찾아
       [구법=직전 연혁본] vs [신법=최신 현행본]으로 대조
    3) 비교할 이전(구법) 원문을 확보하지 못하면 추측하지 않고 status='no_old_source' 반환
    """
    oc_code = get_secret("LAW_API_OC")
    api_target, stored_law_id, stored_mst_id = _infer_law_api_meta_from_saved_row(reg)
    title = str(reg.get("title") or "").strip()

    if not api_target:
        return {"status": "no_old_source", "message": NO_OLD_SOURCE_NOTICE}
    if not oc_code or "여기에_" in oc_code:
        return {
            "status": "error",
            "message": "`LAW_API_OC`가 설정되지 않아 국가법령정보센터 최신·연혁 원문을 조회할 수 없습니다.",
        }

    if progress_callback:
        progress_callback(f"🔎 '{title}' 최신 법령 정보 조회 중...")

    latest_meta, err_msg = _fetch_latest_law_meta(
        title=title,
        api_target=api_target,
        oc_code=oc_code,
        stored_law_id=stored_law_id,
    )
    if err_msg or not latest_meta:
        return {"status": "error", "message": f"국가법령정보센터 최신 정보 조회 실패: {err_msg}"}

    stored_full = str(reg.get("full_text") or "").strip()
    stored_eff, stored_prom = extract_reg_dates(reg)
    is_db_older, _ = compare_saved_regulation_with_latest(reg, latest_meta)

    # [경로 1] DB에 이전 원문이 있고 최신 개정본과 버전이 다른 경우 → DB(구법) vs API 최신(신법)
    if stored_full and (bool(reg.get("update_needed")) or is_db_older):
        if progress_callback:
            progress_callback(f"📥 '{title}' 최신 개정 원문(신법) 수집 중...")
        new_full = _fetch_full_text_for_law_meta(latest_meta)
        old_label = f"기존 DB 저장본 (시행 {stored_eff}, 공포 {stored_prom})"
        new_label = f"최신 현행본 (시행 {latest_meta['effective_date']}, {latest_meta['promulgation_info']})"
        comp_sig = f"db_{stored_eff}_{stored_mst_id or 'na'}__VS__api_{latest_meta['effective_date']}_{latest_meta['mst_id']}"
        return {
            "status": "ok",
            "old_text": stored_full,
            "new_text": new_full,
            "old_label": old_label,
            "new_label": new_label,
            "comparison_sig": comp_sig,
            "latest_meta": latest_meta,
        }

    # [경로 2] DB가 이미 최신본이거나 비어 있는 경우 → 연혁 목록에서 직전 차수(구법) 원문 조회
    if progress_callback:
        progress_callback(f"🕰️ '{title}' 직전 연혁(구법) 차수 조회 중...")

    prev_meta = _fetch_previous_law_history_meta(
        title=title,
        api_target=api_target,
        oc_code=oc_code,
        current_mst_id=latest_meta["mst_id"],
        current_eff_date=latest_meta["effective_date"],
        stored_law_id=latest_meta["law_id"] or stored_law_id,
    )
    if not prev_meta:
        return {"status": "no_old_source", "message": NO_OLD_SOURCE_NOTICE}

    if progress_callback:
        progress_callback(f"📥 직전 연혁(시행 {prev_meta['effective_date']}) 원문 수집 중...")
    try:
        old_full = _fetch_full_text_for_law_meta(prev_meta)
    except Exception:
        return {"status": "no_old_source", "message": NO_OLD_SOURCE_NOTICE}

    if not old_full.strip():
        return {"status": "no_old_source", "message": NO_OLD_SOURCE_NOTICE}

    if stored_full:
        new_full = stored_full
    else:
        if progress_callback:
            progress_callback(f"📥 '{title}' 최신 현행 원문(신법) 수집 중...")
        new_full = _fetch_full_text_for_law_meta(latest_meta)

    old_label = f"직전 연혁본 (시행 {prev_meta['effective_date']}, {prev_meta['promulgation_info']})"
    new_label = f"최신 현행본 (시행 {latest_meta['effective_date']}, {latest_meta['promulgation_info']})"
    comp_sig = f"hist_{prev_meta['effective_date']}_{prev_meta['mst_id']}__VS__cur_{latest_meta['effective_date']}_{latest_meta['mst_id']}"
    return {
        "status": "ok",
        "old_text": old_full,
        "new_text": new_full,
        "old_label": old_label,
        "new_label": new_label,
        "comparison_sig": comp_sig,
        "latest_meta": latest_meta,
    }


def _extract_amendment_reason_snippet(full_text: str) -> str:
    """신법 원문에 '## 개정이유' 섹션이 포함되어 있으면 발췌해 반환합니다."""
    if not full_text:
        return ""
    m = re.search(r"(?ms)^##\s*개정이유\s*\n(.*?)(?=^##\s+|\Z)", full_text)
    if not m:
        return ""
    return re.sub(r"\s+", " ", m.group(1)).strip()[:1200]


def _extract_comparable_units(full_text: str) -> List[Tuple[str, str, str]]:
    """
    법령·행정규칙 원문에서 조문(제N조, 제N조의M) 및 별표·서식([별표 N], [서식 N]) 단위를
    순서대로 추출해 [(unit_key, display_no, clean_body), ...] 목록을 반환합니다.
    """
    if not full_text:
        return []

    raw_sections = _split_regulation_sections(full_text)
    units: List[Tuple[str, str, str]] = []
    seen_counts: Dict[str, int] = {}

    for lbl, chunk in raw_sections:
        lines = [ln for ln in chunk.splitlines() if ln.strip()]
        if not lines:
            continue
        first_raw = lines[0].lstrip("#").strip()

        # 상단 문서 헤더/메타정보/개정이유/구간 제목(## 전체 조문 원문 등)은 조문 대비에서 제외
        if lines[0].strip().startswith("# ") or first_raw in (
            "개정이유",
            "전체 조문 원문",
            "행정규칙·고시 전체 본문",
        ) or first_raw.startswith("별표·서식 목록 및 내용"):
            continue

        # 본문에서 헤더 첫 줄과 파일 다운로드 링크 줄 제외
        body_lines = lines[1:] if lines[0].strip().startswith("###") else lines
        cleaned_lines = [
            ln for ln in body_lines
            if not ln.strip().startswith("- 파일 바로가기:")
        ]
        body_text = "\n".join(cleaned_lines).strip()
        if not body_text:
            continue

        # 조문번호 또는 별표·서식 키 정규화
        m_art = re.match(r"^(제\s*\d+\s*조(?:\s*의\s*\d+)?)", first_raw)
        m_annex = re.match(r"^\[?\s*(별표|서식)\s*(\d+(?:\s*의\s*\d+)?)\s*\]?", first_raw)

        if m_art:
            base_key = re.sub(r"\s+", "", m_art.group(1))
            display_no = first_raw[:54]
        elif m_annex:
            base_key = f"{m_annex.group(1)} {re.sub(r'\s+', '', m_annex.group(2))}"
            display_no = first_raw[:54]
        else:
            # 행정규칙 등 일반 섹션
            base_key = re.sub(r"\s+", " ", first_raw)[:40]
            display_no = first_raw[:54]

        # 동일 키가 중복 등장할 경우 번호 꼬리표를 붙여 덮어쓰기 방지
        cnt = seen_counts.get(base_key, 0) + 1
        seen_counts[base_key] = cnt
        unit_key = base_key if cnt == 1 else f"{base_key}#{cnt}"
        units.append((unit_key, display_no, body_text))

    return units


def _normalize_clause_for_diff(text_val: str) -> str:
    """공백·줄바꿈·마크다운 기호 차이로 인한 오탐을 줄이기 위한 비교용 정규화 텍스트를 만듭니다."""
    s = re.sub(r"[`*]+", "", text_val or "")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def build_old_new_comparison_rows(old_text: str, new_text: str) -> List[Dict[str, str]]:
    """
    구법 원문과 신법 원문을 조문(제N조, 별표·서식 등) 단위로 매칭해
    [{조문번호, 변경구분, 구법, 신법}, ...] 형태의 신·구법 대비표 데이터를 생성합니다.
    """
    old_units = _extract_comparable_units(old_text)
    new_units = _extract_comparable_units(new_text)

    old_map: Dict[str, Tuple[str, str]] = {k: (disp, body) for k, disp, body in old_units}
    new_map: Dict[str, Tuple[str, str]] = {k: (disp, body) for k, disp, body in new_units}
    old_order = [k for k, _, _ in old_units]
    new_order = [k for k, _, _ in new_units]

    # 신법 순서를 기본 골격으로 삼고, 삭제된 구법 조문은 원래 상대 위치에 삽입
    ordered_keys: List[str] = []
    added = set()
    new_idx_map = {k: idx for idx, k in enumerate(new_order)}
    deleted_after: Dict[int, List[str]] = {}
    last_matched_new_idx = -1

    for k in old_order:
        if k in new_idx_map:
            last_matched_new_idx = new_idx_map[k]
        else:
            deleted_after.setdefault(last_matched_new_idx, []).append(k)

    # 맨 앞(-1)에 있던 삭제 조문 추가
    for dk in deleted_after.get(-1, []):
        if dk not in added:
            ordered_keys.append(dk)
            added.add(dk)

    for idx, nk in enumerate(new_order):
        if nk not in added:
            ordered_keys.append(nk)
            added.add(nk)
        for dk in deleted_after.get(idx, []):
            if dk not in added:
                ordered_keys.append(dk)
                added.add(dk)

    rows: List[Dict[str, str]] = []
    for key in ordered_keys:
        in_old = key in old_map
        in_new = key in new_map

        if in_old and in_new:
            old_disp, old_body = old_map[key]
            new_disp, new_body = new_map[key]
            change_type = (
                "유지"
                if _normalize_clause_for_diff(old_body) == _normalize_clause_for_diff(new_body)
                else "개정"
            )
            rows.append(
                {
                    "조문번호": new_disp or old_disp or key,
                    "변경구분": change_type,
                    "구법": old_body,
                    "신법": new_body,
                }
            )
        elif in_new:
            new_disp, new_body = new_map[key]
            rows.append(
                {
                    "조문번호": new_disp or key,
                    "변경구분": "신설",
                    "구법": "(신설 — 개정 전 원문 없음)",
                    "신법": new_body,
                }
            )
        else:
            old_disp, old_body = old_map[key]
            rows.append(
                {
                    "조문번호": old_disp or key,
                    "변경구분": "삭제",
                    "구법": old_body,
                    "신법": "(삭제됨)",
                }
            )

    return rows


def generate_amendment_analysis_with_gemini(
    title: str,
    old_label: str,
    new_label: str,
    comparison_rows: List[Dict[str, str]],
    model_name: str,
    reason_snippet: str = "",
    max_retries: int = 4,
    base_delay: float = 2.5,
) -> str:
    """
    신·구법 대비표(변경된 조문·별표)와 신법 개정이유 원문만 근거로
    Gemini API를 호출해 구조화된 개정내용 분석을 생성합니다. (429/503 자동 재시도 포함)
    """
    changed_rows = [r for r in comparison_rows if r.get("변경구분") in ("개정", "신설", "삭제")]
    if not changed_rows:
        return (
            "### 1. 핵심 변경 요약\n"
            "- 조문 및 텍스트형 별표 기준에서 구법과 신법 사이의 텍스트 변경사항이 확인되지 않았습니다.\n"
            "- 이미지형 별표·서식 파일 변경 또는 메타데이터(시행예정/공포번호) 갱신일 수 있으므로 "
            "원문 보관함이나 국가법령정보센터 원문 링크에서 별표 PDF를 직접 확인해 주세요.\n\n"
            "### 2. 적용 대상·기준·기한 등 주요 변화\n"
            "- 제공된 신·구법 대비표에서 텍스트 변경사항 미확인\n\n"
            "### 3. 현장 확인 포인트\n"
            "- 별표·서식 첨부 파일(PDF/HWP) 개정 여부 확인"
        )

    api_key = get_secret("GEMINI_API_KEY")
    genai.configure(api_key=api_key)

    model = genai.GenerativeModel(
        model_name=model_name,
        system_instruction=AMENDMENT_ANALYSIS_SYSTEM_INSTRUCTION,
        generation_config={"temperature": 0.0, "top_p": 0.85},
    )

    # 토큰 효율과 정확도를 위해 변경된 조문·별표만 최대 35건(조문당 구/신 각 900자 이내) 주입
    diff_blocks: List[str] = []
    for idx, row in enumerate(changed_rows[:35], start=1):
        art_no = row.get("조문번호", "-")
        chg_type = row.get("변경구분", "-")
        old_b = (row.get("구법") or "")[:900]
        new_b = (row.get("신법") or "")[:900]
        diff_blocks.append(
            f"[{idx}] {art_no} | 변경구분: {chg_type}\n"
            f"- 구법(이전): {old_b}\n"
            f"- 신법(개정): {new_b}"
        )
    omitted_note = (
        f"\n※ 참고: 전체 변경 항목 {len(changed_rows)}건 중 상위 35건을 발췌해 전달했습니다."
        if len(changed_rows) > 35
        else ""
    )

    reason_block = f"\n[신법 원문 개정이유]\n{reason_snippet}\n" if reason_snippet else ""

    user_prompt = (
        f"법령·규정명: {title}\n"
        f"- 구법 기준: {old_label}\n"
        f"- 신법 기준: {new_label}\n"
        f"- 변경 통계: 전체 {len(comparison_rows)}개 조문/별표 중 변경 {len(changed_rows)}건 "
        f"(개정 {sum(1 for r in changed_rows if r['변경구분'] == '개정')}건, "
        f"신설 {sum(1 for r in changed_rows if r['변경구분'] == '신설')}건, "
        f"삭제 {sum(1 for r in changed_rows if r['변경구분'] == '삭제')}건)\n"
        f"{reason_block}\n"
        f"[신·구법 대비표 원문]\n"
        + "\n\n".join(diff_blocks)
        + omitted_note
        + "\n\n※ 필수 준수: 제공된 신·구법 원문 및 대비표에 명시된 내용만 근거로 작성하고, "
        "원문에 없는 조문·수치·해석은 절대 추측하거나 추가하지 말 것."
    )

    status_box = st.empty()
    last_err: Optional[Exception] = None

    for attempt in range(max_retries + 1):
        try:
            if attempt == 0:
                status_box.info("🤖 신·구법 대비표를 바탕으로 Gemini 개정내용 분석을 생성 중입니다...")
            else:
                status_box.info(f"🔄 AI 서버 재연결 시도 중... ({attempt}/{max_retries}회차)")

            response = model.generate_content(user_prompt)
            out_text = getattr(response, "text", None)
            if not out_text or not out_text.strip():
                raise ValueError("Gemini API가 빈 응답을 반환했습니다.")
            status_box.empty()
            return out_text.strip()
        except Exception as err:
            last_err = err
            retryable, reason = is_retryable_gemini_error(err)
            if retryable and attempt < max_retries:
                wait_sec = base_delay * (2 ** attempt) + random.uniform(0.5, 1.5)
                status_box.warning(
                    f"⚠️ {reason} 발생! 약 {wait_sec:.1f}초 후 자동 재시도합니다... ({attempt + 1}/{max_retries})"
                )
                time.sleep(wait_sec)
                continue
            status_box.empty()
            if not retryable:
                raise RuntimeError(f"Gemini 개정내용 분석 오류(재시도 불가): {reason}") from err
            break

    raise RuntimeError(
        f"AI 서버 혼잡(429/503 등)으로 총 {max_retries + 1}회 시도했으나 실패했습니다. (마지막 오류: {last_err})"
    ) from last_err


def _normalize_change_label(raw_label: str) -> str:
    """이전 캐시에 저장된 '현행유지'도 표준 라벨 '유지'로 통일합니다."""
    val = str(raw_label or "").strip()
    if val in ("현행유지", "유지"):
        return "유지"
    if val in ("신설", "개정", "삭제"):
        return val
    return val or "개정"


LEGAL_DIFF_TOKEN_RE = re.compile(
    r"\r\n|\n|[ \t]+|\d+(?:[.,]\d+)*|[가-힣A-Za-z]+|.",
    flags=re.DOTALL,
)


def _tokenize_for_legal_diff(text_val: str) -> List[str]:
    """
    법령 조문 텍스트를 공백·줄바꿈·수치(5,000 / 12.6)·단어·구두점 토큰으로 분해합니다.
    원문 글자 하나도 손실되지 않고 `"".join(tokens) == text_val`이 항상 성립합니다.
    """
    if not text_val:
        return []
    return LEGAL_DIFF_TOKEN_RE.findall(text_val)


def _render_diff_segment_html(segment: str, is_changed: bool, keyword: str = "") -> str:
    """
    단일 텍스트 조각을 먼저 HTML 이스케이프(+검색어 하이라이트)한 뒤,
    변경 구간(is_changed=True)이면 줄바꿈(<br/>)을 안전하게 유지하면서 <span class="diff-added">로 감쌉니다.
    """
    if not segment:
        return ""

    if not is_changed or not segment.strip():
        escaped_hl, _ = _escape_and_highlight_plain(segment, keyword)
        return escaped_hl.replace("\r\n", "\n").replace("\n", "<br/>")

    # 줄바꿈 경계마다 <span>을 닫고 열어 태그 깨짐 없이 깔끔히 렌더링
    norm_seg = segment.replace("\r\n", "\n")
    lines = norm_seg.split("\n")
    rendered_lines: List[str] = []
    for ln in lines:
        if not ln:
            rendered_lines.append("")
            continue
        if not ln.strip():
            escaped_ws, _ = _escape_and_highlight_plain(ln, keyword)
            rendered_lines.append(escaped_ws)
            continue
        # 앞뒤 순수 공백은 <span> 바깥에 두어 여백이 지저분하게 칠해지지 않게 정리
        m_lead = re.match(r"^([ \t]*)(.*?)([ \t]*)$", ln)
        lead_ws, core_txt, trail_ws = (m_lead.group(1), m_lead.group(2), m_lead.group(3)) if m_lead else ("", ln, "")
        core_hl, _ = _escape_and_highlight_plain(core_txt, keyword)
        rendered_lines.append(f'{lead_ws}<span class="diff-added">{core_hl}</span>{trail_ws}')
    return "<br/>".join(rendered_lines)


def _highlight_revised_text_diff_html(
    old_text: str,
    new_text: str,
    change_type: str,
    keyword: str = "",
) -> str:
    """
    개정 후(신법 DB) 원문에서 개정 전(구법 DB)과 달라진 부분(추가·수정된 문구·수치·날짜·조항)만
    difflib.SequenceMatcher 토큰 단위로 정밀 비교해 <span class="diff-added">로 강조합니다.
    - 연속 변경 토큰 및 변경 구간 사이의 짧은 공백은 자연스럽게 병합해 끊김 없이 읽히게 처리합니다.
    - HTML 이스케이프 후 강조 태그 및 검색어 하이라이트를 적용해 태그 깨짐을 원천 차단합니다.
    """
    new_val = new_text or "-"
    old_val = old_text or ""

    if change_type in ("유지", "삭제"):
        escaped_hl, _ = _escape_and_highlight_plain(new_val, keyword)
        return escaped_hl.replace("\r\n", "\n").replace("\n", "<br/>")

    if change_type == "신설" or not old_val.strip():
        return _render_diff_segment_html(new_val, is_changed=True, keyword=keyword)

    old_tokens = _tokenize_for_legal_diff(old_val)
    new_tokens = _tokenize_for_legal_diff(new_val)
    matcher = difflib.SequenceMatcher(None, old_tokens, new_tokens, autojunk=False)

    # 1) 토큰별 변경 구간 수집 [(text, is_changed), ...]
    raw_chunks: List[Tuple[str, bool]] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            raw_chunks.append(("".join(new_tokens[j1:j2]), False))
        elif tag == "insert":
            raw_chunks.append(("".join(new_tokens[j1:j2]), True))
        elif tag == "replace":
            old_part = "".join(old_tokens[i1:i2])
            new_part = "".join(new_tokens[j1:j2])
            # 숫자/연도 토큰(예: 5,000 -> 3,000, 2024 -> 2025)은 숫자 전체를 한 덩어리로 강조해야 가독성이 높으므로
            # 문자 단위 분할에서 제외하고, 순수 한글 문구 치환일 때만 정밀 대조
            is_numeric_change = bool(
                re.fullmatch(r"[\d,.\-%]+", old_part.strip())
                or re.fullmatch(r"[\d,.\-%]+", new_part.strip())
            )
            if (
                not is_numeric_change
                and 4 <= len(old_part) <= 45
                and 4 <= len(new_part) <= 45
                and "\n" not in old_part
                and "\n" not in new_part
            ):
                char_sm = difflib.SequenceMatcher(None, old_part, new_part, autojunk=False)
                if char_sm.ratio() >= 0.45:
                    for c_tag, _, _, cj1, cj2 in char_sm.get_opcodes():
                        if c_tag == "equal":
                            raw_chunks.append((new_part[cj1:cj2], False))
                        elif c_tag in ("insert", "replace"):
                            raw_chunks.append((new_part[cj1:cj2], True))
                    continue
            raw_chunks.append((new_part, True))
        # tag == "delete": 개정 후 셀에는 존재하지 않으므로 생략

    # 2) 연속 변경 구간 병합 + 두 변경 구간 사이의 짧은 공백/가운뎃점(' ', '·')은 자연스럽게 하나로 연결
    merged: List[Tuple[str, bool]] = []
    for seg_txt, is_chg in raw_chunks:
        if not seg_txt:
            continue
        if merged and merged[-1][1] == is_chg:
            merged[-1] = (merged[-1][0] + seg_txt, is_chg)
        else:
            merged.append((seg_txt, is_chg))

    smoothed: List[Tuple[str, bool]] = []
    idx = 0
    while idx < len(merged):
        txt, is_chg = merged[idx]
        if (
            not is_chg
            and smoothed
            and smoothed[-1][1] is True
            and idx + 1 < len(merged)
            and merged[idx + 1][1] is True
            and "\n" not in txt
            and len(txt) <= 2
            and txt.strip() in ("", "·", "ㆍ", ",", "-", "/")
        ):
            # [변경] + [짧은 공백/구분자] + [변경] → 하나의 연속 변경 구간으로 병합
            smoothed[-1] = (smoothed[-1][0] + txt + merged[idx + 1][0], True)
            idx += 2
            continue
        if smoothed and smoothed[-1][1] == is_chg:
            smoothed[-1] = (smoothed[-1][0] + txt, is_chg)
        else:
            smoothed.append((txt, is_chg))
        idx += 1

    return "".join(
        _render_diff_segment_html(seg_txt, is_changed=is_chg, keyword=keyword)
        for seg_txt, is_chg in smoothed
    )


def _render_old_new_comparison_table_html(
    rows: List[Dict[str, str]],
    keyword: str = "",
    old_col_title: str = "개정 전(구법 DB)",
    new_col_title: str = "개정 후(신법 DB)",
) -> str:
    """
    개정 전후 비교표(조문 | 변경구분 | 개정 전(구법 DB) | 개정 후(신법 DB))를
    스마트폰 화면에서도 가로로 과도하게 삐져나가지 않는 반응형 HTML 표로 렌더링합니다.
    - 개정 전(구법 DB) 셀은 기준 원문으로 깔끔히 유지하고,
      개정 후(신법 DB) 셀에는 개정 전 대비 추가·수정된 구간을 정밀 강조(.diff-added)합니다.
    - 원문 문구·수치·조항 번호는 임의로 요약하거나 변형하지 않고 원문 그대로 표시합니다.
    """
    if not rows:
        return '<div class="amend-empty-box">조건에 해당하는 조문·항목이 없습니다.</div>'

    badge_cls_map = {
        "개정": "diff-badge-rev",
        "신설": "diff-badge-add",
        "삭제": "diff-badge-del",
        "유지": "diff-badge-same",
    }

    tr_parts: List[str] = []
    for row in rows:
        art_html, _ = _escape_and_highlight_plain(str(row.get("조문번호") or "-"), keyword)
        chg = _normalize_change_label(str(row.get("변경구분") or "개정"))
        b_cls = badge_cls_map.get(chg, "diff-badge-rev")

        old_raw = str(row.get("구법") or "-")
        new_raw = str(row.get("신법") or "-")
        # 개정 전(구법 DB) 셀은 기준 원문으로 깔끔히 유지, 개정 후(신법 DB) 셀만 달라진 부분 정밀 강조
        old_html, _ = _escape_and_highlight_plain(old_raw, keyword)
        old_html = old_html.replace("\r\n", "\n").replace("\n", "<br/>")
        new_html = _highlight_revised_text_diff_html(
            old_text=old_raw,
            new_text=new_raw,
            change_type=chg,
            keyword=keyword,
        )

        art_title_plain = str(row.get("조문번호") or "-")
        tr_parts.append(
            "<tr>"
            f'<td class="amend-col-no" title="{html.escape(art_title_plain, quote=True)}">'
            f'<div class="amend-no-inner">{art_html}</div></td>'
            f'<td class="amend-col-type"><span class="diff-badge {b_cls}">{html.escape(chg)}</span></td>'
            f'<td class="amend-col-text"><div class="amend-cell-scroll">{old_html}</div></td>'
            f'<td class="amend-col-text"><div class="amend-cell-scroll">{new_html}</div></td>'
            "</tr>"
        )

    return (
        '<div class="diff-legend-note">'
        '💡 <strong>개정 후(신법 DB)</strong> 셀의 '
        '<span class="diff-added">연두색 강조</span> 부분은 개정 전(구법 DB) 대비 추가·수정된 내용입니다.'
        "</div>"
        '<div class="amend-table-wrap">'
        '<table class="amend-table">'
        "<colgroup>"
        '<col class="col-no"/>'
        '<col class="col-type"/>'
        '<col class="col-old"/>'
        '<col class="col-new"/>'
        "</colgroup>"
        "<thead><tr>"
        "<th>조문</th>"
        "<th>변경구분</th>"
        f"<th>{html.escape(old_col_title)}</th>"
        f"<th>{html.escape(new_col_title)}</th>"
        "</tr></thead>"
        f"<tbody>{''.join(tr_parts)}</tbody>"
        "</table>"
        "</div>"
    )


def format_previous_version_choice_label(prev_reg: Dict[str, Any]) -> str:
    """구법 DB 레코드 1건을 드롭다운 선택용 차수 라벨로 포맷합니다."""
    eff_d, prom_d = extract_reg_dates(prev_reg)
    mst, _, _, prom_no = extract_reg_meta_fields(prev_reg)
    no_part = f"제{prom_no}호" if prom_no else ""
    mst_part = f"MST {mst}" if mst else ""
    reason_part = str(prev_reg.get("archived_reason") or "").strip()
    extras = " · ".join([p for p in (no_part, mst_part, reason_part) if p])
    suffix = f" ({extras})" if extras else ""
    return f"시행 {eff_d} · 공포 {prom_d}{suffix}"


def compare_current_and_previous_db_regulations(
    current_reg: Dict[str, Any],
    previous_reg: Dict[str, Any],
    model_name: str,
    include_ai_analysis: bool = True,
    progress_callback=None,
) -> Dict[str, Any]:
    """
    신법 DB(saved_regulations) 원문과 구법 DB(previous_regulations) 원문을 직접 대조해
    조문·별표별 개정 전후 비교표와 근거 기반 AI 핵심 변경 요약을 생성하고 Neon DB에 캐시 저장합니다.
    """
    doc_key = str(current_reg.get("doc_key") or "").strip()
    title = str(current_reg.get("title") or "").strip()
    old_text = str(previous_reg.get("full_text") or "").strip()
    new_text = str(current_reg.get("full_text") or "").strip()

    if not old_text:
        return {"status": "no_old_source", "message": NO_PREVIOUS_DB_NOTICE, "title": title, "doc_key": doc_key}
    if not new_text:
        return {"status": "error", "message": "신법 DB에 저장된 원문 본문이 비어 있습니다.", "title": title, "doc_key": doc_key}

    old_mst, old_eff, old_prom, old_no = extract_reg_meta_fields(previous_reg)
    new_mst, new_eff, new_prom, new_no = extract_reg_meta_fields(current_reg)
    old_eff_disp, old_prom_disp = extract_reg_dates(previous_reg)
    new_eff_disp, new_prom_disp = extract_reg_dates(current_reg)

    old_label = f"구법 DB (시행 {old_eff_disp}, 공포 {old_prom_disp}" + (f", 제{old_no}호)" if old_no else ")")
    new_label = f"신법 DB (시행 {new_eff_disp}, 공포 {new_prom_disp}" + (f", 제{new_no}호)" if new_no else ")")
    comp_sig = f"prevdb_{previous_reg.get('id', '0')}_{old_mst or old_eff}__VS__curdb_{current_reg.get('id', '0')}_{new_mst or new_eff}"

    if progress_callback:
        progress_callback(f"📊 '{title}' 신법 DB vs 구법 DB 조문·별표 비교표 생성 중...")

    comp_rows = build_old_new_comparison_rows(old_text, new_text)
    analysis_md = ""
    used_model = "DB 비교표 전용 (AI 미사용)"
    if include_ai_analysis:
        if progress_callback:
            progress_callback(f"🤖 '{title}' 근거 기반 AI 핵심 변경 요약 생성 중...")
        reason_snip = _extract_amendment_reason_snippet(new_text)
        analysis_md = generate_amendment_analysis_with_gemini(
            title=title,
            old_label=old_label,
            new_label=new_label,
            comparison_rows=comp_rows,
            model_name=model_name,
            reason_snippet=reason_snip,
        )
        used_model = model_name

    upsert_amendment_analysis(
        doc_key=doc_key,
        title=title,
        comparison_sig=comp_sig,
        old_version_label=old_label,
        new_version_label=new_label,
        comparison_rows=comp_rows,
        analysis_markdown=analysis_md,
        model_name=used_model,
    )
    changed_cnt = sum(1 for r in comp_rows if _normalize_change_label(r.get("변경구분", "")) in ("개정", "신설", "삭제"))
    return {
        "status": "ok",
        "title": title,
        "doc_key": doc_key,
        "comparison_sig": comp_sig,
        "total_rows": len(comp_rows),
        "changed_rows": changed_cnt,
    }


def run_amendment_comparison_for_regulation(
    reg: Dict[str, Any],
    model_name: str,
    include_ai_analysis: bool = True,
    progress_callback=None,
) -> Dict[str, Any]:
    """
    단일 법령·고시에 대해 최신 원문과 개정 바로 전 원문을 확보하고,
    조문·항목별 개정 전후 비교표(원문 무손실 보존)와 선택적 AI 개정내용 분석을 생성해 Neon DB에 저장합니다.
    """
    doc_key = str(reg.get("doc_key") or "").strip()
    title = str(reg.get("title") or "").strip()

    src_res = fetch_old_and_new_regulation_texts(reg, progress_callback=progress_callback)
    if src_res["status"] != "ok":
        return {"status": src_res["status"], "message": src_res["message"], "title": title, "doc_key": doc_key}

    if progress_callback:
        progress_callback(f"📊 '{title}' 조문·항목별 개정 전후 비교표 생성 중...")

    comp_rows = build_old_new_comparison_rows(src_res["old_text"], src_res["new_text"])
    analysis_md = ""
    used_model = "비교표 전용 (AI 미사용)"
    if include_ai_analysis:
        if progress_callback:
            progress_callback(f"🤖 '{title}' 근거 기반 AI 개정내용 분석 생성 중...")
        reason_snip = _extract_amendment_reason_snippet(src_res["new_text"])
        analysis_md = generate_amendment_analysis_with_gemini(
            title=title,
            old_label=src_res["old_label"],
            new_label=src_res["new_label"],
            comparison_rows=comp_rows,
            model_name=model_name,
            reason_snippet=reason_snip,
        )
        used_model = model_name

    upsert_amendment_analysis(
        doc_key=doc_key,
        title=title,
        comparison_sig=src_res["comparison_sig"],
        old_version_label=src_res["old_label"],
        new_version_label=src_res["new_label"],
        comparison_rows=comp_rows,
        analysis_markdown=analysis_md,
        model_name=used_model,
    )
    changed_cnt = sum(1 for r in comp_rows if _normalize_change_label(r.get("변경구분", "")) in ("개정", "신설", "삭제"))
    return {
        "status": "ok",
        "title": title,
        "doc_key": doc_key,
        "total_rows": len(comp_rows),
        "changed_rows": changed_cnt,
    }


ASCII_BOX_CHARS_RE = re.compile(r"[┌┐└┘├┤┬┴┼─│┏┓┗┛┣┫┳┻╋━┃═║╔╗╚╝╠╣╦╩╬]")
PURE_BORDER_LINE_RE = re.compile(r"^[\s┌┐└┘├┤┬┴┼─┏┓┗┛┣┫┳┻╋━═╔╗╚╝╠╣╦╩╬\-\+_=]+$")


def _split_regulation_sections(full_text: str) -> List[Tuple[str, str]]:
    """
    저장된 전체 원문을 조문(제N조)·별표·서식·섹션 단위로 나누어 목차/바로가기 선택기 목록을 만듭니다.
    - 마크다운 헤더(## / ###)가 있으면 우선 분할하고, 헤더가 없는 원문도 제N조 / [별표 N] / [서식 N] 패턴으로 분할합니다.
    """
    if not full_text:
        return []

    if re.search(r"(?m)^#{2,3}\s+", full_text):
        parts = re.split(r"(?m)(?=^#{2,3}\s+)", full_text)
    else:
        parts = re.split(r"(?m)(?=^(?:제\s*\d+\s*조(?:\s*의\s*\d+)?|\[?(?:별표|서식)\s*\d+))", full_text)

    sections: List[Tuple[str, str]] = []
    for idx, part in enumerate(parts):
        chunk = part.strip()
        if not chunk:
            continue
        first_line = chunk.splitlines()[0].lstrip("#").strip()
        clean_title = first_line[:68] if first_line else f"구간 {idx + 1}"

        if re.search(r"(별표|서식)", clean_title):
            badge = "📎"
        elif re.match(r"^제\s*\d+\s*조", clean_title):
            badge = "📜"
        elif "KOSHA" in clean_title.upper():
            badge = "📘"
        else:
            badge = "📌"

        sections.append((f"{badge} {clean_title}", chunk))
    return sections


def _escape_and_highlight_plain(text_val: str, keyword: str) -> Tuple[str, int]:
    """일반 텍스트를 HTML 이스케이프한 뒤 검색어만 <mark> 태그로 안전하게 하이라이트합니다."""
    escaped = html.escape(text_val or "", quote=False)
    kw = (keyword or "").strip()
    if not kw:
        return escaped, 0
    escaped_kw = html.escape(kw, quote=False)
    pattern = re.compile(re.escape(escaped_kw), re.IGNORECASE)
    highlighted, hits = pattern.subn(
        lambda m: f'<mark class="kw-hl" style="background-color:#fff3a8;padding:0 2px;border-radius:2px;">{m.group(0)}</mark>',
        escaped,
    )
    return highlighted, hits


def _format_inline_markdown_safe(line: str, keyword: str) -> Tuple[str, int]:
    """
    한 줄의 마크다운(링크·굵게·인라인코드)을 HTML 태그 깨짐 없이 안전하게 변환하고
    검색어 하이라이트(<mark>)를 링크 URL 외부 텍스트에만 적용합니다.
    """
    tokens = re.split(r"(\[[^\]]+\]\(https?://[^)\s]+\))", line)
    out_parts: List[str] = []
    total_hits = 0

    for tok in tokens:
        link_match = re.fullmatch(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", tok)
        if link_match:
            lbl_raw, href_raw = link_match.group(1), link_match.group(2)
            lbl_hl, h = _escape_and_highlight_plain(lbl_raw, keyword)
            total_hits += h
            safe_href = html.escape(href_raw, quote=True)
            out_parts.append(f'<a href="{safe_href}" target="_blank" rel="noopener noreferrer">{lbl_hl}</a>')
        else:
            seg, h = _escape_and_highlight_plain(tok, keyword)
            total_hits += h
            seg = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", seg)
            seg = re.sub(r"`([^`]+)`", r"<code>\1</code>", seg)
            out_parts.append(seg)
    return "".join(out_parts), total_hits


def _is_pipe_table_line(line: str, allow_single_pipe: bool = False) -> bool:
    """파이프(| 또는 │)로 열이 나뉜 표 행인지 판별합니다."""
    stripped = line.strip()
    if not stripped or PURE_BORDER_LINE_RE.match(stripped):
        return False
    pipe_cnt = stripped.count("│") + stripped.count("|")
    if pipe_cnt >= 2:
        return True
    if allow_single_pipe and pipe_cnt == 1:
        # 링크/구분 메타 라인(- **출처:** ... | **구분:** ...)은 표로 오인하지 않도록 제외
        if stripped.startswith(("- **", "* **", "#")):
            return False
        return True
    return False


def _clean_cell_box_artifacts(cell_text: str) -> str:
    """셀 내부에 섞인 순수 박스 테두리 기호만 정리하고 법령 수치·자격·연수·대수 텍스트는 그대로 보존합니다."""
    cleaned = re.sub(r"[┌┐└┘├┤┬┴┼─┏┓┗┛┣┫┳┻╋━═╔╗╚╝╠╣╦╩╬]+", " ", cell_text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    # 단독 파이프 파편만 양 끝에서 정리
    return cleaned.strip("|│ ")


def _split_pipe_cells(line: str) -> List[str]:
    """파이프(| 또는 │) 구분 행에서 각 열의 셀 텍스트를 추출합니다."""
    norm = line.strip().replace("│", "|").replace("┃", "|").replace("║", "|")
    if norm.startswith("|"):
        norm = norm[1:]
    if norm.endswith("|"):
        norm = norm[:-1]
    return [_clean_cell_box_artifacts(c) for c in norm.split("|")]


KOREAN_PARTICLE_STARTS = (
    "을", "를", "이", "가", "은", "는", "의", "에", "에서", "로", "으로",
    "와", "과", "및", "등", "이상", "이하", "미만", "초과", "것", "함", "할", "한",
)
CLAUSE_MARKER_START_RE = re.compile(
    r"^(?:[가-하]\.\s*|[가-하]\)\s*|\d+\)\s*|\d+\.\s*|[①-⑮]\s*|비고[:\s]?|※\s*|-\s*|•\s*)"
)


def _append_cell_line(existing: str, addition: str) -> str:
    """여러 줄로 나뉜 ASCII 셀 텍스트를 조문 기호(가., 1), 비고 등)는 줄바꿈하고 문장 조각은 자연스럽게 이어 붙입니다."""
    add = addition.strip()
    if not add:
        return existing
    if not existing:
        return add
    if CLAUSE_MARKER_START_RE.match(add):
        return f"{existing}\n{add}"
    # 이전 줄 끝이 한글이고 다음 줄이 단독 조사/어미 파편으로 시작하면 공백 없이 이어 붙임
    first_tok = add.split()[0]
    if existing[-1].isalnum() and first_tok in KOREAN_PARTICLE_STARTS and len(first_tok) <= 2:
        return f"{existing}{add}"
    return f"{existing} {add}"


def _merge_logical_pipe_rows(table_lines: List[str]) -> List[List[str]]:
    """
    ASCII 박스 구분선(├───┼───┤) 사이의 여러 물리 줄을 하나의 논리 행(예: 4번 국소배기장치 전체)으로 병합합니다.
    - 표의 열이 1줄씩 산산조각 나지 않고 PDF 원본 표와 같은 행 단위로 복원됩니다.
    - 어떤 수치·자격·연수·대수도 삭제하거나 변형하지 않습니다.
    """
    # 먼저 전체 행의 기준 열 수를 파악
    parsed_entries: List[Tuple[str, List[str]]] = []
    col_freq: Dict[int, int] = {}

    for ln in table_lines:
        s = ln.strip()
        if not s:
            continue
        if PURE_BORDER_LINE_RE.match(s):
            parsed_entries.append(("border", []))
            continue
        cells = _split_pipe_cells(ln)
        if cells and all(re.fullmatch(r"[:\-\s─━]+", c or "-") for c in cells):
            parsed_entries.append(("border", []))
            continue
        if any(c for c in cells):
            parsed_entries.append(("data", cells))
            col_freq[len(cells)] = col_freq.get(len(cells), 0) + 1

    if not col_freq:
        return []

    target_cols = max(col_freq.items(), key=lambda kv: kv[1])[0]
    # 데이터 행 사이에 실제 행 구분선이 몇 번 나오는지 계산 (헤더 구분선 1개 + 하단 테두리만 있는 2열 표 구분용)
    data_indices = [idx for idx, (kind, _) in enumerate(parsed_entries) if kind == "data"]
    inner_border_count = 0
    if len(data_indices) >= 2:
        first_d, last_d = data_indices[0], data_indices[-1]
        inner_border_count = sum(
            1 for idx in range(first_d + 1, last_d) if parsed_entries[idx][0] == "border"
        )
    has_row_dividers = inner_border_count >= 2

    logical_rows: List[List[str]] = []
    cur_row: Optional[List[str]] = None

    for kind, cells in parsed_entries:
        if kind == "border":
            if cur_row and any(cur_row):
                logical_rows.append(cur_row)
            cur_row = None
            continue

        # 열 수 정규화
        if len(cells) < target_cols:
            cells = cells + [""] * (target_cols - len(cells))
        elif len(cells) > target_cols:
            cells = cells[: target_cols - 1] + [" ".join(cells[target_cols - 1 :]).strip()]

        # 행별 테두리선이 없는 표(예: 2열 '안전검사 대상 | 관련 분야')는 첫 열이 비어 있을 때만 이전 행에 이어붙임
        if not has_row_dividers:
            if cur_row is not None and not cells[0]:
                for ci in range(target_cols):
                    cur_row[ci] = _append_cell_line(cur_row[ci], cells[ci])
            else:
                if cur_row and any(cur_row):
                    logical_rows.append(cur_row)
                cur_row = list(cells)
        else:
            # 행별 구분선이 있는 복합 표(3~5열): 0열에 새 번호(1, 2, 3...)가 나오면 새 논리 행 시작
            is_new_numbered_row = (
                cur_row is not None
                and bool(cur_row[0].strip())
                and bool(re.fullmatch(r"\d+\.?", cells[0].strip()))
            )
            if is_new_numbered_row:
                logical_rows.append(cur_row)
                cur_row = list(cells)
            elif cur_row is None:
                cur_row = list(cells)
            else:
                for ci in range(target_cols):
                    cur_row[ci] = _append_cell_line(cur_row[ci], cells[ci])

    if cur_row and any(cur_row):
        logical_rows.append(cur_row)

    return logical_rows


def _split_inline_legal_clauses(text_val: str) -> List[str]:
    """
    한 줄에 붙어 있는 한국 법령 별표 항목(1. 공통사항, 2. 개별사항, 가.~자., 1)~9), 가)~라), 비고)을
    가독성 좋은 줄 단위로 분리합니다. 원문 수치와 단어는 단 한 글자도 삭제하지 않습니다.
    """
    if not text_val:
        return []
    t = text_val.replace("\r\n", "\n")
    # 주요 대항목(1. 공통사항, 2. 개별사항) 앞 줄바꿈
    t = re.sub(r"(?<!\n)\s+(?=(?:1\.\s*공통사항|2\.\s*개별사항))", "\n", t)
    # 가.~차. 목 앞 줄바꿈 (문장 중간 '가. 인력기준', '나. 시설' 등 분리)
    t = re.sub(r"(?<!\n)\s+(?=[가나다라마바사아자차카타파하]\.\s+)", "\n", t)
    # 1) ~ 15) 번호 항목 앞 줄바꿈
    t = re.sub(r"(?<!\n)\s+(?=(?:[1-9]|1[0-5])\)\s+)", "\n", t)
    # 가) ~ 자) 하위 항목 앞 줄바꿈
    t = re.sub(r"(?<!\n)\s+(?=[가나다라마바사아자]\)\s+)", "\n", t)
    # 비고 / ※ 앞 줄바꿈
    t = re.sub(r"(?<!\n)\s+(?=(?:비고\s*[:\.]?|※\s*))", "\n", t)
    return [ln.strip() for ln in t.splitlines() if ln.strip()]


def _format_structured_clause_html(text_val: str, keyword: str) -> Tuple[str, int]:
    """
    별표·조문 텍스트를 한국 법령 계층(공통/개별사항 → 가.나.다. → 1)2)3) → 가)나) → 비고)에 맞춰
    줄바꿈·들여쓰기 HTML과 안전한 검색어 하이라이트로 변환합니다.
    """
    clause_lines = _split_inline_legal_clauses(text_val)
    parts: List[str] = []
    total_hits = 0

    for ln in clause_lines:
        formatted, h = _format_inline_markdown_safe(ln, keyword)
        total_hits += h

        if re.match(r"^(?:1\.\s*공통사항|2\.\s*개별사항)", ln):
            parts.append(f'<div class="annex-major-head">{formatted}</div>')
        elif re.match(r"^[가나다라마바사아자차]\.\s*(?:인력기준|시설\s*및\s*장비기준|기타|일반기준)", ln):
            parts.append(f'<div class="annex-sub-head">{formatted}</div>')
        elif re.match(r"^(?:비고|※)", ln):
            parts.append(f'<div class="annex-note-box">{formatted}</div>')
        elif re.match(r"^[가나다라마바사아자]\)\s*", ln):
            parts.append(f'<div class="annex-alpha-item">{formatted}</div>')
        elif re.match(r"^\d+\)\s*", ln):
            parts.append(f'<div class="annex-num-item">{formatted}</div>')
        elif re.match(r"^[가나다라마바사아자차카타파하]\.\s*", ln):
            parts.append(f'<div class="annex-sub-item">{formatted}</div>')
        else:
            parts.append(f'<div class="reg-para">{formatted}</div>')

    return "\n".join(parts), total_hits


def _is_rich_annex_card_table(header_row: List[str], body_rows: List[List[str]]) -> bool:
    """
    3~5열 별표(예: [별표 24] 2. 개별사항 — 번호 | 대상/항목 | 인력기준 | 시설 및 장비기준)처럼
    각 셀에 장문의 항목(가.~자., 1)~3))이 들어 있어 표보다 카드형 2단 레이아웃이 훨씬 읽기 좋은지 판별합니다.
    """
    if len(header_row) < 3 or len(header_row) > 5 or not body_rows:
        return False
    header_joined = " ".join(header_row)
    if any(k in header_joined for k in ("인력", "시설", "장비", "자격", "기준")):
        return True
    avg_len = sum(len(c) for r in body_rows for c in r) / max(1, sum(len(r) for r in body_rows))
    return avg_len >= 45


def _render_annex_cards_from_rows(
    header_row: List[str],
    body_rows: List[List[str]],
    keyword: str,
) -> Tuple[str, int]:
    """
    [별표 24]의 '2. 개별사항'(1~5: 크레인 등 / 프레스 등 / 압력용기 / 국소배기장치 / 종합안전검사기관) 같은
    복합 별표 행을 PDF 스타일 카드(항목 헤더 + 2단 인력기준 / 시설·장비기준 패널)로 렌더링합니다.
    """
    cards_html: List[str] = []
    total_hits = 0
    num_cols = len(header_row)

    for row_idx, row in enumerate(body_rows, start=1):
        padded = row + [""] * (num_cols - len(row))

        # 0열이 번호(1, 2, 3...)이고 1열이 항목명인 경우 합쳐서 카드 제목으로 구성
        if num_cols >= 4 and re.fullmatch(r"\d+\.?", padded[0].strip()):
            card_title_raw = f"{padded[0].strip().rstrip('.')}. {padded[1].strip()}"
            pane_start_col = 2
        else:
            card_title_raw = padded[0].strip() or f"항목 {row_idx}"
            pane_start_col = 1

        title_html, h_t = _format_inline_markdown_safe(card_title_raw, keyword)
        total_hits += h_t

        panes_html: List[str] = []
        for ci in range(pane_start_col, num_cols):
            col_name = header_row[ci].strip() or f"기준 {ci}"
            cell_val = padded[ci].strip()
            if not cell_val:
                continue
            pane_icon = "👷" if "인력" in col_name else ("🔧" if ("시설" in col_name or "장비" in col_name) else "📋")
            col_title_html, h_c = _format_inline_markdown_safe(col_name, keyword)
            body_html, h_b = _format_structured_clause_html(cell_val, keyword)
            total_hits += h_c + h_b
            panes_html.append(
                f'<div class="annex-card-pane">'
                f'<div class="annex-pane-title">{pane_icon} {col_title_html}</div>'
                f"{body_html}"
                f"</div>"
            )

        if panes_html:
            cards_html.append(
                f'<div class="annex-card">'
                f'<div class="annex-card-head">{title_html}</div>'
                f'<div class="annex-card-grid">{"".join(panes_html)}</div>'
                f"</div>"
            )

    return "\n".join(cards_html), total_hits


def _render_pipe_block_html(table_lines: List[str], keyword: str) -> Tuple[str, int]:
    """
    연속된 ASCII/파이프 표 행을 논리 행 단위로 병합한 뒤:
    - 복합 3~5열 별표(예: 인력기준 / 시설·장비기준) → PDF 스타일 구조화 카드(.annex-card)
    - 2열 표(예: 안전검사 대상 | 관련 분야) 및 정형 2~8열 표 → 깔끔한 HTML 표(.reg-table)
    - 비정형 ASCII 도식 → 고정폭 스크롤 박스(.reg-ascii-box)
    """
    rows = _merge_logical_pipe_rows(table_lines)
    if not rows:
        return "", 0

    max_cols = max(len(r) for r in rows)
    min_cols = min(len(r) for r in rows)

    if 2 <= max_cols <= 8 and (max_cols - min_cols) <= 2 and len(rows) >= 2:
        header_cells = rows[0] + [""] * (max_cols - len(rows[0]))
        body_rows = rows[1:]

        # [별표 24] 2. 개별사항 같은 장문 3~5열 별표 → PDF 스타일 카드(항목명 + 인력기준/시설·장비기준)
        if _is_rich_annex_card_table(header_cells, body_rows):
            return _render_annex_cards_from_rows(header_cells, body_rows, keyword)

        # 2열 표(안전검사 대상 | 관련 분야 등) 및 일반 정형 표 → HTML 표
        total_hits = 0
        thead_tds = []
        for cell in header_cells:
            c_html, h = _format_inline_markdown_safe(cell, keyword)
            total_hits += h
            thead_tds.append(f"<th>{c_html}</th>")

        tbody_trs = []
        for r in body_rows:
            padded = r + [""] * (max_cols - len(r))
            tds = []
            for ci, cell in enumerate(padded):
                if "\n" in cell or CLAUSE_MARKER_START_RE.search(cell):
                    c_html, h = _format_structured_clause_html(cell, keyword)
                else:
                    c_html, h = _format_inline_markdown_safe(cell, keyword)
                total_hits += h
                cell_tag = f"<td><strong>{c_html}</strong></td>" if (max_cols == 2 and ci == 0) else f"<td>{c_html}</td>"
                tds.append(cell_tag)
            tbody_trs.append("<tr>" + "".join(tds) + "</tr>")

        table_html = (
            '<div class="reg-table-wrap"><table class="reg-table">'
            f"<thead><tr>{''.join(thead_tds)}</tr></thead>"
            f"<tbody>{''.join(tbody_trs)}</tbody>"
            "</table></div>"
        )
        return table_html, total_hits

    # 비정형/복잡한 ASCII 별표·서식 → 순수 테두리 clutter만 정리한 뒤 고정폭 스크롤 박스 출력
    clean_ascii_lines = [ln.rstrip() for ln in table_lines if not PURE_BORDER_LINE_RE.match(ln.strip())]
    ascii_text = "\n".join(clean_ascii_lines)
    hl_ascii, hits = _escape_and_highlight_plain(ascii_text, keyword)
    return f'<pre class="reg-ascii-box">{hl_ascii}</pre>', hits


def _restore_smashed_ascii_newlines(raw_text: str) -> str:
    """이전 저장본에서 한 줄로 뭉쳐 있던 ASCII 박스선(┌, ├, └ 등)을 줄바꿈 복원해 표로 정리할 수 있게 만듭니다."""
    if not raw_text or not ASCII_BOX_CHARS_RE.search(raw_text):
        return raw_text or ""
    restored = re.sub(r"(?<!\n)\s*([┌├└┏┣┗╔╠╚][─━═┬┴┼┳┻╋╦╩╬]{2,})", r"\n\1", raw_text)
    restored = re.sub(r"([┐┤┘┓┫┛╗╣╝])\s*(?=[^\n])", r"\1\n", restored)
    return restored


CAS_NUMBER_RE = re.compile(r"\b\d{2,7}-\d{2}-\d\b")
ANNEX13_QTY_HINT_RE = re.compile(r"(?:제조|취급|저장|^\s*\d[\d,]*(?:\s*kg)?\s*$)")


def _is_annex13_section(raw_text: str) -> bool:
    """
    텍스트가 '산업안전보건법 시행령 [별표 13] 유해·위험물질 규정량(제43조제1항 관련)'
    단일 섹션인지 정확히 판별합니다. (별표 24 등 다른 별표와 절대 충돌하지 않도록 엄격 조건 적용)
    """
    if not raw_text:
        return False
    # 전체 법령(조문 + 여러 별표 묶음)이 통째로 들어온 경우는 단일 별표 13 분기 제외
    if "## 전체 조문 원문" in raw_text:
        return False
    head = raw_text[:450]
    if re.search(r"유해[·ㆍ\s]*위험물질\s*규정량", head):
        return True
    if re.search(r"별표\s*13\b", head) and (
        "규정량" in raw_text or "제43조제1항" in raw_text or "인화성 가스" in raw_text
    ):
        return True
    return False


def _split_annex13_parts(raw_text: str) -> Tuple[List[str], str, str]:
    """
    [별표 13] 원문을 (상단 제목/링크 줄 목록, 1~51번 물질 본문 영역, 비고 1~8번 영역)으로 정확히 분리합니다.
    - 줄바꿈이 없거나 파이프(|)가 섞여 한 줄로 이어져 들어오는 API 원문도 헤더/본문/비고를 정확히 나눕니다.
    """
    lines = (raw_text or "").splitlines()

    header_lines: List[str] = []
    body_start = 0
    for idx, ln in enumerate(lines):
        s = ln.strip()
        if not s:
            body_start = idx + 1
            continue
        if s.startswith("#") or s.startswith("- 파일 바로가기") or s.startswith("- **"):
            header_lines.append(ln)
            body_start = idx + 1
            continue
        break

    rest_text = "\n".join(lines[body_start:]).strip()

    # 1) 맨 끝 '비고' 이후 영역 분리 (줄바꿈 유무 무관, '비고 1.' / '비 고 1.' / 독립 줄 '비고' 모두 감지)
    notes_text = ""
    table_text = rest_text

    # 표 뒤쪽에서 '비고'가 나오는 지점을 탐색 (헤더나 물질명과 혼동되지 않도록 뒤쪽 패턴 우선)
    note_patterns = [
        r"(?:^|\n|\s|[|│])\[?\s*비\s*고\s*\]?\s*[:.]?\s*(?:\n\s*|\s+)1\.\s*",
        r"(?m)^[\s┌┐└┘├┤┬┴┼─│|]*\[?\s*비\s*고\s*\]?[\s│|:.]*$",
    ]
    split_pos: Optional[int] = None
    for pat in note_patterns:
        matches = list(re.finditer(pat, rest_text))
        if matches:
            split_pos = matches[-1].start()
            break

    if split_pos is not None:
        table_text = rest_text[:split_pos].strip()
        notes_text = rest_text[split_pos:].strip()

    # 2) 본문 앞부분의 표 헤더('번호 ... 유해·위험물질 ... CAS번호 ... 규정량(kg)') 제거
    header_strip_re = re.compile(
        r"^.*?(?:규정\s*수?량\s*\(\s*kg\s*\)|규정량\s*\(\s*킬로그램\s*\))[\s|│─┌┐└┘├┤┬┴┼]*",
        re.DOTALL | re.IGNORECASE,
    )
    m_hdr = header_strip_re.match(table_text)
    if m_hdr and m_hdr.end() < len(table_text):
        table_text = table_text[m_hdr.end() :].strip()

    return header_lines, table_text, notes_text


ANNEX13_QTY_STD_RE = re.compile(
    r"제조\s*[·ㆍ]?\s*취급(?:\s*[·ㆍ]?\s*저장)?\s*[:：]\s*[\d,]+(?:\s*\(\s*저장\s*[:：]\s*[\d,]+\s*\))?"
)
ANNEX13_QTY_REV_RE = re.compile(
    r"[\d,]+(?:\s*\(\s*저장\s*[:：]\s*[\d,]+\s*\))?\s*제조\s*[·ㆍ]?\s*취급(?:\s*[·ㆍ]?\s*저장)?\s*[:：]?"
)
ANNEX13_CAS_GROUP_RE = re.compile(r"\b\d{2,7}-\d{2}-\d(?:\s*,\s*\d{2,7}-\d{2}-\d)*\b")
ANNEX13_UNIT_FOLLOW_RE = re.compile(
    r"^(?:%|퍼센트|이상|이하|미만|초과|kg|g|mg|ml|L|℃|도|기압|mmHg|kPa|MPa|bar|개월|년|일|시간|분|초|배|종|개|호|항|조)\b",
    re.IGNORECASE,
)


def _is_valid_annex13_row_start(body_norm: str, num_start: int, num_end: int) -> bool:
    """
    정규화 문자열에서 잡힌 1~51 숫자가 농도(94.5%, 65%, 12.6%)·규정량(1,000)·화합물 치환기(1,3-부타디엔)가 아닌
    실제 별표 행 번호 시작인지 판별합니다.
    """
    # 앞 문자가 소수점/쉼표/하이픈/콜론이면 행 번호가 아님 (예: 94.5, 5,000, 75-21-8, 저장: 200)
    if num_start > 0:
        prev_ch = body_norm[num_start - 1]
        if prev_ch in ".,-:/(":
            return False
        prev_ctx = body_norm[max(0, num_start - 12) : num_start].strip()
        if re.search(r"(?:농도|함량|중량|비중|인화점|끓는점|온도|압력|제|별표)$", prev_ctx):
            return False

    # 뒤쪽 공백 다음 토큰 검사
    after = body_norm[num_end:]
    if not after.startswith(" "):
        return False
    after_stripped = after.lstrip()
    if not after_stripped:
        return False
    # 숫자 바로 뒤가 %, 퍼센트, 이상/이하, ℃, kg 등 단위면 행 번호가 아님
    if ANNEX13_UNIT_FOLLOW_RE.match(after_stripped):
        return False
    # 행 번호 뒤에는 한글/영문/괄호/화학명 숫자접두(예: 1,3-부타디엔, 2-니트로프로판, n-부틸...)가 와야 함
    first_ch = after_stripped[0]
    if not (
        ("가" <= first_ch <= "힣")
        or ("A" <= first_ch <= "Z")
        or ("a" <= first_ch <= "z")
        or first_ch in "(["
        or bool(re.match(r"^\d(?:,\d)*-[가-힣A-Za-z]", after_stripped))
    ):
        return False
    return True


def _parse_annex13_substance_rows(table_text: str) -> List[Dict[str, str]]:
    """
    [별표 13] 유해·위험물질 규정량(1~51번) 정규식 토큰 매칭 파서.
    - 줄바꿈이나 파이프(|) 구조에 의존하지 않고, 박스선·파이프·연속 공백을 단일 공백으로 정규화한 뒤
      순차 번호(1→2→...→51) 경계로 각 항목을 정확히 분리합니다.
    - 각 항목에서 규정량(제조·취급·저장 패턴 및 역순 패턴), CAS번호(다중 쉼표 포함), 유해·위험물질명을 추출합니다.
    - 원본 번호, 물질명, CAS번호, 규정량(kg) 수치는 단 하나도 임의로 수정하지 않습니다.
    """
    if not table_text:
        return []

    # 1) 박스 기호, 파이프(|), 줄바꿈, 연속 공백을 단일 공백으로 정규화
    norm = re.sub(r"[┌┐└┘├┤┬┴┼─│┏┓┗┛┣┫┳┻╋━┃═║╔╗╚╝╠╣╦╩╬|]+", " ", table_text)
    # 본문 중간에 반복 삽입된 페이지 헤더 제거
    norm = re.sub(
        r"번호\s+유해\s*[·ㆍ]?\s*위험물질\s+(?:화학물질등록번호\s*\(?\s*)?CAS\s*번호\)?\s+규정\s*수?량\s*\(\s*kg\s*\)",
        " ",
        norm,
        flags=re.IGNORECASE,
    )
    body_norm = re.sub(r"\s+", " ", norm).strip()
    if not body_norm:
        return []

    # 2) 모든 1~51 후보 숫자 토큰 수집 (소수·쉼표숫자·하이픈숫자·농도% 배제)
    candidates: List[Tuple[int, int, int]] = []  # (num_int, match_start, num_end)
    for m in re.finditer(r"(?:^|\s)(\d{1,2})(?=\s+)", body_norm):
        num_str = m.group(1)
        num_val = int(num_str)
        if num_val < 1 or num_val > 51:
            continue
        num_start = m.start(1)
        num_end = m.end(1)
        if _is_valid_annex13_row_start(body_norm, num_start, num_end):
            candidates.append((num_val, num_start, num_end))

    if not candidates:
        return []

    # 3) 순차 번호(prev + 1 우선, 누락 시 다음 최소 유효 번호)로 실제 행 시작 경계 확정
    boundaries: List[Tuple[int, int, int]] = []
    search_idx = 0
    expected = 1

    # 1번이 있으면 1번부터 시작, 없으면 1~51 중 가장 먼저 나오는 유효 번호부터 시작
    first_one = next((i for i, c in enumerate(candidates) if c[0] == 1), None)
    if first_one is not None:
        boundaries.append(candidates[first_one])
        search_idx = first_one + 1
        expected = 2
    else:
        boundaries.append(candidates[0])
        search_idx = 1
        expected = candidates[0][0] + 1

    while expected <= 51 and search_idx < len(candidates):
        # 우선: 정확히 expected(= 이전 번호 + 1)인 후보 탐색
        exact_matches = [
            i for i in range(search_idx, len(candidates)) if candidates[i][0] == expected
        ]
        if exact_matches:
            # 여러 후보가 있으면 직전 텍스트가 규정량 숫자·닫는괄호·kg로 끝나는 후보를 우선 선택
            chosen_i = exact_matches[0]
            for ci in exact_matches:
                pos = candidates[ci][1]
                prev_tail = body_norm[max(0, pos - 24) : pos].strip()
                if re.search(r"(?:[\d,]|\)|kg|저장\s*:|취급\s*:)\s*$", prev_tail):
                    chosen_i = ci
                    break
            boundaries.append(candidates[chosen_i])
            search_idx = chosen_i + 1
            expected += 1
            continue

        # 누락 번호 대비: expected보다 큰 번호 중 가장 작은 번호로 안전 점프
        future_larger = [
            (candidates[i][0], i)
            for i in range(search_idx, len(candidates))
            if candidates[i][0] > expected - 1
        ]
        if not future_larger:
            break
        next_min_num = min(n for n, _ in future_larger)
        chosen_i = next(i for n, i in future_larger if n == next_min_num)
        boundaries.append(candidates[chosen_i])
        search_idx = chosen_i + 1
        expected = next_min_num + 1

    # 4) 확정된 경계별로 [규정량(kg)], [CAS번호], [유해·위험물질] 토큰 추출
    rows: List[Dict[str, str]] = []
    for idx, (num_val, _, num_end) in enumerate(boundaries):
        slice_end = boundaries[idx + 1][1] if idx + 1 < len(boundaries) else len(body_norm)
        segment = body_norm[num_end:slice_end].strip()
        if not segment:
            continue

        # (a) 규정량 추출 (정방향 → 역순 → 끝단 숫자 폴백)
        qty_str = ""
        m_qty = ANNEX13_QTY_STD_RE.search(segment)
        if m_qty:
            qty_str = re.sub(r"\s+", " ", m_qty.group(0)).strip()
            segment = (segment[: m_qty.start()] + " " + segment[m_qty.end() :]).strip()
        else:
            m_qty_rev = ANNEX13_QTY_REV_RE.search(segment)
            if m_qty_rev:
                qty_str = re.sub(r"\s+", " ", m_qty_rev.group(0)).strip()
                segment = (segment[: m_qty_rev.start()] + " " + segment[m_qty_rev.end() :]).strip()

        # (b) CAS번호 추출 (쉼표로 이어진 다중 CAS 포함 전부 수집, 없으면 '-')
        cas_matches = ANNEX13_CAS_GROUP_RE.findall(segment)
        cas_tokens: List[str] = []
        for cm in cas_matches:
            for single_cas in re.split(r"\s*,\s*", cm):
                sc = single_cas.strip()
                if sc and sc not in cas_tokens:
                    cas_tokens.append(sc)
        cas_str = ", ".join(cas_tokens) if cas_tokens else "-"
        if cas_matches:
            segment = ANNEX13_CAS_GROUP_RE.sub(" ", segment)

        # (c) 위에서 '제조·취급' 키워드 없이 숫자만 남은 규정량(예: 5,000 / 200,000) 폴백 추출
        if not qty_str:
            m_tail_num = re.search(r"(?:^|\s)(\d{1,3}(?:,\d{3})+|\d{2,6})\s*$", segment)
            if m_tail_num:
                qty_str = m_tail_num.group(1).strip()
                segment = segment[: m_tail_num.start()].strip()

        # (d) 나머지 텍스트에서 파이프/단독 하이픈·쉼표 정리 → 유해·위험물질명
        name_str = re.sub(r"[|│]+", " ", segment)
        name_str = re.sub(r"\s*,\s*(?=,|$)", "", name_str)
        name_str = re.sub(r"\s+-\s*$", "", name_str)
        name_str = re.sub(r"^\s*-\s+", "", name_str)
        name_str = re.sub(r"\s+", " ", name_str).strip(" ,;-")

        rows.append(
            {
                "num": str(num_val),
                "name": name_str or "-",
                "cas": cas_str,
                "qty": qty_str or "-",
            }
        )

    return rows


def _render_annex13_notes_html(notes_text: str, keyword: str) -> Tuple[str, int]:
    """
    [별표 13] 하단 '비고' 영역(1~8번, 7번 가·나목 산식, 주) 및 C/T 설명 포함)을
    물질 표와 분리된 독립 안내 카드 HTML로 깔끔하게 줄바꿈해 렌더링합니다.
    """
    if not notes_text or not notes_text.strip():
        return "", 0

    cleaned_lines = []
    for ln in notes_text.splitlines():
        if PURE_BORDER_LINE_RE.match(ln.strip()):
            continue
        c = _clean_cell_box_artifacts(ln)
        if c:
            cleaned_lines.append(c)

    joined = "\n".join(cleaned_lines)
    joined = re.sub(r"^\s*\[?\s*비\s*고\s*\]?\s*[:.]?\s*", "", joined).strip()
    if not joined:
        return "", 0

    # 1.~8. 번호 항목, 가./나. 하위 목, 주), 산식(R = ...), C/T 설명 앞 줄바꿈 정리 (원문 무수정)
    joined = re.sub(r"(?<!\n)\s+(?=[1-8]\.\s+)", "\n", joined)
    joined = re.sub(r"(?<!\n)\s+(?=[가나다라]\.\s+)", "\n", joined)
    joined = re.sub(r"(?<!\n)\s+(?=주\)\s*)", "\n", joined)
    joined = re.sub(r"(?<!\n)\s+(?=(?:R\s*=|단,\s*C|여기서\s*C|C\s*[:：=]|T\s*[:：=]))", "\n", joined)

    html_parts: List[str] = ['<div class="annex13-notes-title">📌 비고 (적용 기준 및 합산 산식)</div>']
    total_hits = 0

    for ln in [x.strip() for x in joined.splitlines() if x.strip()]:
        ln_html, h = _format_inline_markdown_safe(ln, keyword)
        total_hits += h

        if re.match(r"^(?:R\s*=|C\d*\s*/\s*T\d*)", ln):
            html_parts.append(f'<div class="annex13-formula-box">{ln_html}</div>')
        elif re.match(r"^(?:[가나다라]\.\s*|주\)\s*)", ln) or re.match(r"^(?:[CT]\d*\s*[:：=]|여기서\s*[CT]|단,\s*)", ln):
            html_parts.append(f'<div class="annex13-note-sub">{ln_html}</div>')
        else:
            html_parts.append(f'<div class="annex13-note-item">{ln_html}</div>')

    return f'<div class="annex13-notes-section">{"".join(html_parts)}</div>', total_hits


def _try_render_annex13_html(
    raw_text: str,
    keyword: str = "",
    wrap_scroll_box: bool = True,
) -> Tuple[Optional[str], int]:
    """
    [별표 13] 유해·위험물질 규정량 전용 HTML 렌더러입니다.
    - 상단 제목(차분한 크기) + PDF/HWP 링크 + 정돈된 4열 표(번호 | 유해·위험물질 | CAS번호 | 규정량(kg)) + 분리된 비고 카드(1~8번)
    - 파싱된 물질 행이 0건이면 None을 반환해 기본 렌더러로 안전하게 폴백합니다.
    """
    header_lines, table_text, notes_text = _split_annex13_parts(raw_text)
    substance_rows = _parse_annex13_substance_rows(table_text)
    if not substance_rows:
        return None, 0

    blocks: List[str] = []
    total_hits = 0

    # 1) 상단 제목 및 파일 바로가기 링크
    for ln in header_lines:
        s = ln.strip()
        if s.startswith("### "):
            txt_h, h = _format_inline_markdown_safe(s[4:].strip(), keyword)
            total_hits += h
            blocks.append(f'<div class="reg-h3">{txt_h}</div>')
        elif s.startswith("## "):
            txt_h, h = _format_inline_markdown_safe(s[3:].strip(), keyword)
            total_hits += h
            blocks.append(f'<div class="reg-h2">{txt_h}</div>')
        elif s.startswith("# "):
            txt_h, h = _format_inline_markdown_safe(s[2:].strip(), keyword)
            total_hits += h
            blocks.append(f'<div class="reg-h1">{txt_h}</div>')
        elif s.startswith("- "):
            txt_h, h = _format_inline_markdown_safe(s[2:].strip(), keyword)
            total_hits += h
            blocks.append(f'<div class="reg-para">• {txt_h}</div>')

    blocks.append(f'<div class="annex-major-head">🧪 유해·위험물질 규정량 표 (총 {len(substance_rows)}건)</div>')

    # 2) 정돈된 4열 표: 번호 | 유해·위험물질 | CAS번호 | 규정량(kg)
    trs: List[str] = []
    for row in substance_rows:
        num_h, h0 = _format_inline_markdown_safe(row["num"], keyword)
        name_h, h1 = _format_inline_markdown_safe(row["name"], keyword)
        cas_h, h2 = _format_inline_markdown_safe(row["cas"], keyword)
        qty_display = re.sub(r"\s*\(\s*저장\s*[:：]", "\n(저장:", row["qty"])
        qty_lines = [q.strip() for q in qty_display.splitlines() if q.strip()]
        qty_parts = []
        h3 = 0
        for ql in qty_lines:
            qh, hq = _format_inline_markdown_safe(ql, keyword)
            h3 += hq
            qty_parts.append(qh)
        qty_h = "<br/>".join(qty_parts) if qty_parts else "-"
        total_hits += h0 + h1 + h2 + h3
        trs.append(f"<tr><td>{num_h}</td><td>{name_h}</td><td>{cas_h}</td><td>{qty_h}</td></tr>")

    table_html = (
        '<div class="reg-table-wrap">'
        '<table class="reg-table annex13-table">'
        '<thead><tr><th>번호</th><th>유해·위험물질</th><th>CAS번호</th><th>규정량(kg)</th></tr></thead>'
        f"<tbody>{''.join(trs)}</tbody>"
        "</table></div>"
    )
    blocks.append(table_html)

    # 3) 분리된 '비고' 영역 (1~8번, 7번 가·나목 산식, 주) 및 C/T 설명)
    if notes_text:
        notes_html, h_notes = _render_annex13_notes_html(notes_text, keyword)
        total_hits += h_notes
        if notes_html:
            blocks.append(notes_html)

    inner = "\n".join(blocks)
    if wrap_scroll_box:
        return f'<div class="reg-scroll-box">{inner}</div>', total_hits
    return inner, total_hits


def _render_formatted_regulation_html(
    raw_text: str,
    keyword: str = "",
    wrap_scroll_box: bool = True,
) -> Tuple[str, int]:
    """
    저장된 법령·별표·KOSHA GUIDE 원문을 모바일/PC에서 PDF처럼 깔끔하게 읽을 수 있는 안전한 HTML로 변환합니다.
    0) [별표 13] 유해·위험물질 규정량 전용 분기(4열 표 + 비고 1~8번 분리) 우선 적용
    1) 깨진 ASCII 박스선 제거 및 논리 행 병합 → 2열 표 / PDF 스타일 카드(인력기준·시설장비기준) / 고정폭 스크롤 박스
    2) 공통사항(1. 공통사항, 가.~다., 1)~3), 가)~나), 비고) 자동 줄바꿈·들여쓰기 구조화
    3) 제목 크기를 차분한 계층(1.2rem / 1.12rem / 1.04rem)으로 축소
    4) HTML 이스케이프 후 <mark> 검색어 하이라이트 안전 적용
    """
    if not raw_text:
        return '<div class="reg-scroll-box">(표시할 본문 내용이 없습니다.)</div>', 0

    # [전용 분기] 산업안전보건법 시행령 [별표 13] 유해·위험물질 규정량
    if _is_annex13_section(raw_text):
        annex13_html, annex13_hits = _try_render_annex13_html(
            raw_text,
            keyword=keyword,
            wrap_scroll_box=wrap_scroll_box,
        )
        if annex13_html:
            return annex13_html, annex13_hits

    text_norm = _restore_smashed_ascii_newlines(raw_text)
    lines = text_norm.splitlines()
    html_blocks: List[str] = []
    total_hits = 0
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # 1) 순수 ASCII 박스선 / 구분선 줄 처리
        if PURE_BORDER_LINE_RE.match(stripped):
            if stripped in ("---", "***", "___"):
                html_blocks.append('<hr class="reg-hr"/>')
            i += 1
            continue

        # 2) 파이프/ASCII 표 블록 묶음 처리 (논리 행 병합 + 2열 표 / 개별사항 카드 변환)
        next_has_single_pipe = (i + 1 < n) and _is_pipe_table_line(lines[i + 1], allow_single_pipe=True)
        starts_table = (
            _is_pipe_table_line(line)
            or ASCII_BOX_CHARS_RE.search(line)
            or (_is_pipe_table_line(line, allow_single_pipe=True) and next_has_single_pipe)
        )
        if starts_table:
            block_lines: List[str] = []
            while i < n:
                cur = lines[i]
                cur_s = cur.strip()
                if not cur_s:
                    break
                if (
                    _is_pipe_table_line(cur, allow_single_pipe=True)
                    or PURE_BORDER_LINE_RE.match(cur_s)
                    or ASCII_BOX_CHARS_RE.search(cur)
                ):
                    block_lines.append(cur)
                    i += 1
                else:
                    break
            tbl_html, h = _render_pipe_block_html(block_lines, keyword)
            total_hits += h
            if tbl_html:
                html_blocks.append(tbl_html)
            continue

        # 3) 제목 계층 (# / ## / ###) → 차분한 크기(1.2rem / 1.12rem / 1.04rem)
        if stripped.startswith("### "):
            h_txt, h = _format_inline_markdown_safe(stripped[4:].strip(), keyword)
            total_hits += h
            html_blocks.append(f'<div class="reg-h3">{h_txt}</div>')
            i += 1
            continue
        if stripped.startswith("## "):
            h_txt, h = _format_inline_markdown_safe(stripped[3:].strip(), keyword)
            total_hits += h
            html_blocks.append(f'<div class="reg-h2">{h_txt}</div>')
            i += 1
            continue
        if stripped.startswith("# "):
            h_txt, h = _format_inline_markdown_safe(stripped[2:].strip(), keyword)
            total_hits += h
            html_blocks.append(f'<div class="reg-h1">{h_txt}</div>')
            i += 1
            continue

        # 4) 일반 조문·별표 본문 (공통사항/개별사항/가.나.다./1)2)3)/비고 자동 계층 정리)
        if stripped.startswith("- ") or stripped.startswith("* "):
            body_html, h = _format_inline_markdown_safe(stripped[2:].strip(), keyword)
            total_hits += h
            html_blocks.append(f'<div class="reg-para">• {body_html}</div>')
        else:
            clause_html, h = _format_structured_clause_html(stripped, keyword)
            total_hits += h
            html_blocks.append(clause_html)
        i += 1

    inner_html = "\n".join(html_blocks)
    if wrap_scroll_box:
        return f'<div class="reg-scroll-box">{inner_html}</div>', total_hits
    return inner_html, total_hits


# ------------------------------------------------------------------------------
# [블록 10] 메인 화면 구성 (5개 탭: 관련법령 개정현황 / 빠른 검색 / 신규 검토 / 원문 보관함 / 저장 이력)
# 비유: 로그인 도어락을 열고 들어오면 가장 먼저 '관련법령 개정현황' 대시보드가 열리며,
#       현장 검색·교차검토·원문 보관·이력관리를 한 손으로 처리하는 작업실입니다.
# ------------------------------------------------------------------------------
def _format_checked_timestamp(val: Any) -> str:
    """last_checked_at 값을 한국 시간(KST) 기준 보기 좋은 문자열(YYYY-MM-DD HH:MM)로 변환합니다."""
    if not val:
        return "미점검"
    try:
        dt_val: Optional[datetime] = None
        if isinstance(val, datetime):
            dt_val = val
        elif isinstance(val, str):
            dt_val = datetime.fromisoformat(val.replace("Z", "+00:00"))
        if dt_val is None:
            return str(val)[:16]
        if dt_val.tzinfo is None:
            dt_val = dt_val.replace(tzinfo=timezone.utc)
        return dt_val.astimezone(KST).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(val)[:16]


def _run_batch_refresh_updated_regulations(target_rows: List[Dict[str, Any]]) -> None:
    """
    update_needed=True인 저장 법령·고시 항목을 일괄 업데이트합니다.
    기존 신법 DB 원문을 구법 DB로 자동 이관한 뒤 최신 신법 원문으로 갱신합니다.
    """
    refreshable = [r for r in target_rows if _infer_law_api_meta_from_saved_row(r)[0] is not None]
    if not refreshable:
        st.info("자동 갱신 가능한 국가법령정보센터 법령·고시 항목이 없습니다.")
        return

    prog = st.empty()
    ok_cnt = 0
    archived_cnt = 0
    total_chars = 0
    fail_msgs: List[str] = []
    for idx, reg in enumerate(refreshable, start=1):
        prog.info(f"🔄 구법 DB 이관 및 최신 신법 원문 갱신 중 ({idx}/{len(refreshable)}): {reg.get('title', '')}")
        try:
            _, char_len, _, archived = refresh_saved_regulation_from_api(reg)
            ok_cnt += 1
            if archived:
                archived_cnt += 1
            total_chars += char_len
        except Exception as err:
            fail_msgs.append(f"- {reg.get('title', '')}: {mask_sensitive_text(err)}")
    prog.empty()

    if ok_cnt > 0:
        st.session_state["revision_action_flash"] = (
            "success",
            f"✅ 기존 신법 원문({archived_cnt}건)을 구법 DB로 이관하고, 최신 신법 원문({ok_cnt}건 · {total_chars:,}자)으로 업데이트했습니다.",
        )
    if fail_msgs:
        st.session_state["revision_action_warn"] = "일부 항목 갱신 실패:\n" + "\n".join(fail_msgs)
    st.rerun()


def _render_saved_regulation_detail(
    reg: Dict[str, Any],
    key_prefix: str,
    initial_kw: str = "",
    show_delete: bool = True,
    is_previous_db: bool = False,
) -> None:
    """
    신법 DB 또는 구법 DB에 저장된 원문 1건의 메타정보, (신법 DB의 경우) 개정 알림/최신 DB 갱신 버튼,
    개인 메모, 조항·별표 목차 바로가기 + 독립 스크롤 구조화 뷰어, 다운로드/삭제 버튼을 렌더링합니다.
    """
    reg_id = int(reg["id"])
    reg_title = str(reg.get("title") or "제목 없음")
    reg_cat = str(reg.get("category") or "-")
    reg_group = classify_regulation_group(reg)
    reg_full = str(reg.get("full_text") or "")
    reg_memo = str(reg.get("user_memo") or "")
    reg_url = str(reg.get("source_url") or "")
    eff_date, prom_date = extract_reg_dates(reg)
    mst_val, _, _, prom_no_val = extract_reg_meta_fields(reg)
    saved_at_str = _format_checked_timestamp(reg.get("saved_at"))
    checked_at_str = _format_checked_timestamp(reg.get("last_checked_at"))
    is_update_needed = (not is_previous_db) and bool(reg.get("update_needed"))
    latest_notice = str(reg.get("latest_notice") or "").strip()
    archived_reason = str(reg.get("archived_reason") or "").strip()
    can_refresh = (not is_previous_db) and (_infer_law_api_meta_from_saved_row(reg)[0] is not None)

    # 과거 저장본에 구형 KOSHA URL이나 쿼리 파라미터가 섞여 있어도 신규 포털 고정 URL로 정리
    if "kosha" in reg_url.lower() and ("guidanceSearch.do" in reg_url or "tech-support/search?" in reg_url):
        reg_url = KOSHA_PORTAL_GUIDE_URL
    link_md = f"[공식 원문 바로가기 🔗]({reg_url})" if reg_url else "링크 없음"

    badge_html = ' <span class="update-badge-inline">⚠️ DB 업데이트 필요</span>' if is_update_needed else ""
    st.markdown(f'<div class="reg-h2">{html.escape(reg_title)}{badge_html}</div>', unsafe_allow_html=True)

    if is_update_needed:
        st.warning(
            f"⚠️ **DB 업데이트 필요**\n\n{latest_notice or '국가법령정보센터 최신 공포·시행 정보와 차이가 감지되었습니다.'}"
        )

    no_mst_line = f" | **공포번호:** `제{prom_no_val}호`" if prom_no_val else ""
    mst_part = f" | **MST:** `{mst_val}`" if mst_val else ""
    if is_previous_db:
        st.markdown(
            f"- **DB 구분:** `🕰️ 구법 DB` | **구분:** `{reg_group}` ({reg_cat}){no_mst_line}{mst_part}\n"
            f"- **시행일:** `{eff_date}` | **공포일:** `{prom_date}` | **이관/저장 시각:** {saved_at_str}\n"
            f"- **저장/이관 사유:** `{archived_reason or '구법 저장'}` | **원문 링크:** {link_md} | **글자 수:** `{len(reg_full):,}자`"
        )
    else:
        st.markdown(
            f"- **DB 구분:** `🟢 신법 DB` | **구분:** `{reg_group}` ({reg_cat}){no_mst_line}{mst_part}\n"
            f"- **시행일:** `{eff_date}` | **공포일:** `{prom_date}` | **최근 개정 점검:** `{checked_at_str}` | **DB 저장:** {saved_at_str}\n"
            f"- **공식 원문 링크:** {link_md} | **저장 글자 수:** `{len(reg_full):,}자`"
        )

    if can_refresh:
        btn_type = "primary" if is_update_needed else "secondary"
        if st.button(
            "🔄 최신 신법으로 업데이트 (기존 신법 → 구법 DB 자동 이관)",
            key=f"{key_prefix}_refresh_one_{reg_id}",
            type=btn_type,
            use_container_width=True,
        ):
            try:
                with st.spinner(f"'{reg_title}' 기존 원문을 구법 DB로 이관하고 최신 신법 원문으로 업데이트 중..."):
                    _, new_chars, new_eff, _ = refresh_saved_regulation_from_api(reg)
                st.session_state["revision_action_flash"] = (
                    "success",
                    f"✅ 기존 신법 원문을 구법 DB로 이관하고, 최신 신법 원문으로 업데이트했습니다. "
                    f"({reg_title} · 시행일 {new_eff} · {new_chars:,}자)",
                )
                st.rerun()
            except Exception as ref_err:
                st.error(f"❌ 최신 원문 갱신 실패: {mask_sensitive_text(ref_err)}")

    # 1) 개인 메모 수정 및 저장
    st.divider()
    col_em, col_eb = st.columns([3, 1.1])
    with col_em:
        edited_memo = st.text_input(
            "📝 내 현장 메모 / 태그",
            value=reg_memo,
            key=f"{key_prefix}_memo_input_{reg_id}",
            placeholder="현장 참고 메모 또는 태그 입력",
        )
    with col_eb:
        st.markdown("<div style='height: 1.75rem;'></div>", unsafe_allow_html=True)
        if st.button("💾 메모 저장", key=f"{key_prefix}_memo_save_{reg_id}", use_container_width=True):
            try:
                if is_previous_db:
                    update_previous_regulation_memo(reg_id, edited_memo)
                else:
                    update_saved_regulation_memo(reg_id, edited_memo)
                st.success("메모가 저장되었습니다.")
                st.rerun()
            except Exception as m_err:
                st.error(f"메모 저장 실패: {m_err}")

    # 2) 원문 내 키워드 찾기(하이라이트) + 조항·별표 목차 바로가기 + 독립 스크롤 뷰어
    st.divider()
    col_find, col_mode = st.columns([2, 1.7])
    with col_find:
        in_doc_kw = st.text_input(
            "🔍 이 원문 안에서 키워드 찾기 (하이라이트)",
            value=initial_kw.strip(),
            key=f"{key_prefix}_indoc_kw_{reg_id}",
            placeholder="예: 규정량, 국소배기장치, 제36조, 별표 13",
        )
    with col_mode:
        view_mode = st.radio(
            "원문 보기 방식",
            options=["📑 조항·별표별 보기", "📄 전체 원문 스크롤"],
            horizontal=True,
            key=f"{key_prefix}_view_mode_{reg_id}",
        )

    sections = _split_regulation_sections(reg_full)

    if view_mode == "📑 조항·별표별 보기" and len(sections) > 1:
        if in_doc_kw.strip():
            matched_sections = [
                (lbl, body) for lbl, body in sections
                if in_doc_kw.strip().lower() in body.lower()
            ]
            if matched_sections:
                st.caption(
                    f"🎯 '{in_doc_kw.strip()}' 일치 조항·별표: {len(matched_sections)}개 "
                    f"(전체 목차 {len(sections)}개 중)"
                )
                display_sections = matched_sections
            else:
                st.warning(f"'{in_doc_kw.strip()}'와 일치하는 구간이 없어 전체 목차({len(sections)}개)를 표시합니다.")
                display_sections = sections
        else:
            display_sections = sections

        sec_labels = [f"[{i}] {lbl}" for i, (lbl, _) in enumerate(display_sections, start=1)]
        chosen_sec_label = st.selectbox(
            "🧭 목차 바로가기 (원하는 제N조 · 별표 · 서식 선택)",
            options=sec_labels,
            key=f"{key_prefix}_sec_sel_{reg_id}",
        )
        chosen_idx = sec_labels.index(chosen_sec_label)
        sec_body = display_sections[chosen_idx][1]
        rendered_sec_html, sec_hits = _render_formatted_regulation_html(
            sec_body,
            keyword=in_doc_kw,
            wrap_scroll_box=True,
        )
        if in_doc_kw.strip():
            st.caption(f"✨ 현재 선택한 조항·별표 내 하이라이트 일치: {sec_hits}곳")
        st.markdown(rendered_sec_html, unsafe_allow_html=True)
    else:
        rendered_full_html, full_hits = _render_formatted_regulation_html(
            reg_full,
            keyword=in_doc_kw,
            wrap_scroll_box=True,
        )
        if in_doc_kw.strip():
            st.caption(f"✨ 전체 원문 내 '{in_doc_kw.strip()}' 하이라이트 일치: {full_hits}곳")
        st.markdown(rendered_full_html, unsafe_allow_html=True)

    # 3) 다운로드(.md / .txt) 및 선택적 삭제 버튼
    st.divider()
    safe_doc_fn = re.sub(r"[^\w가-힣-]", "_", reg_title)[:50]
    if show_delete:
        col_d1, col_d2, col_d3 = st.columns(3)
    else:
        col_d1, col_d2 = st.columns(2)
        col_d3 = None

    with col_d1:
        st.download_button(
            label="📥 원문(.md)",
            data=reg_full.encode("utf-8"),
            file_name=f"{safe_doc_fn}.md",
            mime="text/markdown",
            key=f"{key_prefix}_dl_md_{reg_id}",
            use_container_width=True,
        )
    with col_d2:
        st.download_button(
            label="📥 원문(.txt)",
            data=reg_full.encode("utf-8"),
            file_name=f"{safe_doc_fn}.txt",
            mime="text/plain",
            key=f"{key_prefix}_dl_txt_{reg_id}",
            use_container_width=True,
        )
    if show_delete and col_d3 is not None:
        with col_d3:
            if st.button("🗑️ 삭제", key=f"{key_prefix}_del_{reg_id}", use_container_width=True):
                try:
                    if is_previous_db:
                        delete_previous_regulation(reg_id)
                        st.success("구법 DB에서 삭제되었습니다.")
                    else:
                        delete_saved_regulation(reg_id)
                        st.success("신법 DB에서 삭제되었습니다.")
                    st.rerun()
                except Exception as del_err:
                    st.error(f"삭제 실패: {del_err}")


def render_main_app() -> None:
    # 빠른 검색 탭에서 [이 키워드로 현장 법규 검토 이어가기]를 눌렀을 때 신규 검토 탭 입력란을 미리 채워둡니다.
    if "pending_review_keyword" in st.session_state:
        carried_kw = st.session_state.pop("pending_review_keyword")
        st.session_state["review_chemical_input"] = carried_kw
        st.session_state["review_prefill_notice"] = carried_kw

    col_head, col_out = st.columns([4, 1.3])
    with col_head:
        st.markdown('<h3 class="app-header-title">🧪 공공데이터 화공안전 법규 검토</h3>', unsafe_allow_html=True)
        st.caption("국가법령정보센터 · KOSHA Guide 원문 기반 · Neon DB 연동")
    with col_out:
        if st.button("🚪 로그아웃", use_container_width=True):
            for k in list(st.session_state.keys()):
                del st.session_state[k]
            st.rerun()

    # 사이드바(모바일 좌측 상단에서 열림): 모델 선택 및 API 연동 상태 확인
    with st.sidebar:
        st.header("⚙️ 엔진 및 API 상태")
        default_model = get_secret("GEMINI_MODEL", "gemini-2.5-flash")
        model_choices = ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"]
        if default_model not in model_choices:
            model_choices.insert(0, default_model)

        selected_model = st.selectbox("Gemini 모델", model_choices, index=model_choices.index(default_model))

        st.divider()
        law_ok = bool(get_secret("LAW_API_OC") and "여기에_" not in get_secret("LAW_API_OC"))
        kosha_ok = bool(get_secret("DATA_GO_KR_API_KEY") and "여기에_" not in get_secret("DATA_GO_KR_API_KEY"))
        st.markdown(f"- 국가법령정보센터 API: {'🟢 설정됨' if law_ok else '🟡 미설정(직접검색 표기)'}")
        st.markdown(f"- 공공데이터포털 KOSHA API: {'🟢 설정됨' if kosha_ok else '🟡 미설정(공개검색 폴백)'}")
        st.markdown("- Neon PostgreSQL DB: 🟢 설정됨")

    # [주 1회 자동 개정 점검] 로그인 세션당 1회만, 7일 이상 미점검된 저장 법령·고시가 있을 때 자동 비교
    if not st.session_state.get("weekly_rev_checked", False):
        st.session_state["weekly_rev_checked"] = True
        if law_ok:
            try:
                existing_for_check = fetch_saved_regulations(category_filter="전체", search_keyword="", limit=200)
                overdue_items = [
                    r for r in existing_for_check
                    if _infer_law_api_meta_from_saved_row(r)[0] is not None
                    and is_regulation_check_overdue(r.get("last_checked_at"))
                ]
                if overdue_items:
                    with st.spinner(f"🔄 주 1회 자동 개정 점검 중... (미점검 {len(overdue_items)}건 확인)"):
                        auto_res = check_saved_regulations_for_updates(force_all=False)
                    if auto_res["checked"] > 0:
                        st.session_state["weekly_rev_summary"] = (
                            f"주 1회 자동 개정 점검 완료: {auto_res['checked']}건 확인 · "
                            f"DB 업데이트 필요 {auto_res['updates_found']}건 감지"
                        )
            except Exception:
                # 네트워크·API 일시 오류로 로그인 직후 화면 진입이 막히지 않도록 안전하게 무시
                pass

    # 탭 순서: 1. 관련법령 개정현황(기본 첫 화면) / 2. 빠른 법령·지침 검색 / 3. 신규 법규 검토 / 4. 저장된 원문 보관함 / 5. Neon 저장 이력
    tab_status, tab_quick, tab_review, tab_vault, tab_history = st.tabs(
        [
            "📋 관련법령 개정현황",
            "🔎 빠른 법령·지침 검색",
            "🔍 신규 법규 검토",
            "📚 저장된 원문 보관함",
            "🗂️ Neon 저장 이력",
        ]
    )

    # ==========================================================================
    # [탭 1] 관련법령 개정현황 (로그인 직후 기본 화면 · 모바일 최적화 표 · 주 1회 개정 점검)
    # ==========================================================================
    with tab_status:
        st.markdown("#### 📋 관련법령 개정현황")
        st.caption("Neon DB에 저장된 법령·고시·KOSHA GUIDE의 시행·공포일과 최신 개정 여부를 한눈에 확인합니다.")

        flash_msg = st.session_state.pop("revision_action_flash", None)
        if flash_msg:
            f_level, f_text = flash_msg
            if f_level == "success":
                st.success(f_text)
            elif f_level == "warning":
                st.warning(f_text)
            else:
                st.info(f_text)

        flash_warn = st.session_state.pop("revision_action_warn", None)
        if flash_warn:
            st.warning(flash_warn)

        auto_summary = st.session_state.get("weekly_rev_summary")
        if auto_summary:
            st.info(f"🗓️ {auto_summary}")

        try:
            all_saved_rows = fetch_saved_regulations(category_filter="전체", search_keyword="", limit=200)
            update_needed_rows = [r for r in all_saved_rows if bool(r.get("update_needed"))]

            # 가장 최근 점검 시각 계산
            checked_dates = [
                _format_checked_timestamp(r.get("last_checked_at"))
                for r in all_saved_rows
                if r.get("last_checked_at")
            ]
            latest_checked_str = max(checked_dates)[:10] if checked_dates else "미점검"

            # 상단 KPI 요약 카드 (모바일 3열 고정)
            warn_cls = " warn" if update_needed_rows else ""
            st.markdown(
                f"""
                <div class="status-kpi-grid">
                    <div class="status-kpi-card">
                        <div class="status-kpi-label">저장 법령·지침</div>
                        <div class="status-kpi-value">{len(all_saved_rows)}건</div>
                    </div>
                    <div class="status-kpi-card{warn_cls}">
                        <div class="status-kpi-label">DB 업데이트 필요</div>
                        <div class="status-kpi-value">{len(update_needed_rows)}건</div>
                    </div>
                    <div class="status-kpi-card">
                        <div class="status-kpi-label">최근 개정 점검</div>
                        <div class="status-kpi-value" style="font-size:0.9rem;">{html.escape(latest_checked_str)}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            # 수동 즉시 점검 및 업데이트 필요 항목 일괄 갱신 버튼
            if update_needed_rows:
                col_chk, col_upd = st.columns(2)
                with col_chk:
                    manual_check_clicked = st.button(
                        "🔍 지금 개정 여부 확인",
                        key="status_manual_check_btn",
                        use_container_width=True,
                    )
                with col_upd:
                    batch_update_clicked = st.button(
                        f"🔄 업데이트 필요 일괄 갱신 ({len(update_needed_rows)}건)",
                        key="status_batch_refresh_btn",
                        type="primary",
                        use_container_width=True,
                    )
            else:
                manual_check_clicked = st.button(
                    "🔍 지금 개정 여부 확인 (국가법령정보센터 비교)",
                    key="status_manual_check_btn",
                    use_container_width=True,
                )
                batch_update_clicked = False

            if manual_check_clicked:
                chk_prog = st.empty()
                try:
                    chk_res = check_saved_regulations_for_updates(
                        force_all=True,
                        progress_callback=lambda msg: chk_prog.info(msg),
                    )
                    chk_prog.empty()
                    st.session_state["weekly_rev_summary"] = None
                    if chk_res["updates_found"] > 0:
                        st.session_state["revision_action_flash"] = (
                            "warning",
                            f"⚠️ 개정 점검 완료: {chk_res['checked']}건 확인 중 "
                            f"{chk_res['updates_found']}건에서 최신 개정이 감지되었습니다!",
                        )
                    else:
                        st.session_state["revision_action_flash"] = (
                            "success",
                            f"✅ 개정 점검 완료: 총 {chk_res['checked']}건 모두 최신 상태입니다.",
                        )
                    if chk_res["errors"]:
                        st.session_state["revision_action_warn"] = (
                            "일부 항목 점검 참고:\n" + "\n".join([f"- {e}" for e in chk_res["errors"][:6]])
                        )
                    st.rerun()
                except Exception as chk_err:
                    chk_prog.empty()
                    st.error(f"❌ 개정 여부 확인 중 오류: {mask_sensitive_text(chk_err)}")

            if batch_update_clicked:
                _run_batch_refresh_updated_regulations(update_needed_rows)

            # 구분 필터(전체 / 법 / 시행령 / 시행규칙 / 고시 / KOSHA GUIDE) + 검색어 필터
            col_sf, col_sk = st.columns([1.25, 2.0])
            with col_sf:
                status_cat = st.selectbox(
                    "구분 필터",
                    options=["전체", "법", "시행령", "시행규칙", "고시", "KOSHA GUIDE"],
                    index=0,
                    key="status_cat_filter",
                    label_visibility="collapsed",
                )
            with col_sk:
                status_kw = st.text_input(
                    "현황 검색",
                    key="status_kw_filter",
                    placeholder="법령·지침명 또는 메모 키워드 검색",
                    label_visibility="collapsed",
                )

            # 메모리 내 필터링 (DB 재조회 없이 즉시 반응)
            filtered_rows: List[Dict[str, Any]] = []
            kw_low = status_kw.strip().lower()
            for r in all_saved_rows:
                grp = classify_regulation_group(r)
                if status_cat != "전체" and grp != status_cat:
                    continue
                if kw_low:
                    haystack = " ".join(
                        [
                            str(r.get("title") or ""),
                            str(r.get("category") or ""),
                            str(r.get("user_memo") or ""),
                            str(r.get("promulgation_info") or ""),
                            str(r.get("latest_notice") or ""),
                        ]
                    ).lower()
                    if kw_low not in haystack:
                        continue
                filtered_rows.append(r)

            if not all_saved_rows:
                st.info(
                    "아직 Neon DB에 저장된 법령·지침이 없습니다.\n\n"
                    "👉 **[🔎 빠른 법령·지침 검색]** 탭에서 산업안전보건법·화학물질관리법·위험물안전관리법 및 "
                    "KOSHA GUIDE를 검색해 **[💾 원문 DB에 저장]**을 눌러두면 이곳에서 개정현황을 한눈에 관리할 수 있습니다."
                )
            elif not filtered_rows:
                st.info("선택한 구분·검색어 조건에 해당하는 저장 법령·지침이 없습니다.")
            else:
                st.caption(f"표시 중: {len(filtered_rows)}건 (구분: {status_cat})")

                # 모바일(갤럭시 S25+ 등) 최적화 핵심 5열 표 (긴 본문·URL·내부 ID 제외)
                status_table_rows = []
                for r in filtered_rows:
                    grp = classify_regulation_group(r)
                    eff_d, prom_d = extract_reg_dates(r)
                    if bool(r.get("update_needed")):
                        upd_label = "⚠️ DB 업데이트 필요"
                    elif grp == "KOSHA GUIDE":
                        upd_label = "📘 보관됨"
                    else:
                        upd_label = "✅ 최신"
                    status_table_rows.append(
                        {
                            "구분": grp,
                            "법령·지침명": str(r.get("title") or ""),
                            "시행일": eff_d,
                            "공포일": prom_d,
                            "업데이트 상태": upd_label,
                        }
                    )

                st.dataframe(
                    status_table_rows,
                    use_container_width=True,
                    hide_index=True,
                    column_order=["구분", "법령·지침명", "시행일", "공포일", "업데이트 상태"],
                    column_config={
                        "구분": st.column_config.TextColumn("구분", width="small"),
                        "법령·지침명": st.column_config.TextColumn("법령·지침명", width="medium"),
                        "시행일": st.column_config.TextColumn("시행일", width="small"),
                        "공포일": st.column_config.TextColumn("공포일", width="small"),
                        "업데이트 상태": st.column_config.TextColumn("업데이트 상태", width="small"),
                    },
                )

                # 하단 신규 섹션: 신법 DB + 구법 DB 기반 개정 전후 비교표 및 핵심 변경 요약
                st.divider()
                st.markdown("##### ⚖️ 신법 DB + 구법 DB 기반 개정 전후 비교표")
                st.caption(
                    "**신법 DB(`saved_regulations`)**의 현행 원문과 **구법 DB(`previous_regulations`)**에 저장·이관된 "
                    "이전 원문을 조문·별표 단위로 직접 비교합니다. (전체 원문 열람·메모·삭제는 **📚 저장된 원문 보관함** 탭 이용)"
                )

                changed_in_filtered = [r for r in filtered_rows if bool(r.get("update_needed"))]
                label_to_reg: Dict[str, Dict[str, Any]] = {}
                all_choice_labels: List[str] = []
                flagged_choice_labels: List[str] = []

                for idx_r, r in enumerate(filtered_rows, start=1):
                    grp = classify_regulation_group(r)
                    warn_prefix = "⚠️ [개정 감지] " if bool(r.get("update_needed")) else ""
                    lbl = f"[{idx_r}] {warn_prefix}{r.get('title', '')} ({grp})"
                    label_to_reg[lbl] = r
                    all_choice_labels.append(lbl)
                    if bool(r.get("update_needed")):
                        flagged_choice_labels.append(lbl)

                # 빠른 일괄 선택 버튼 (개정 감지 항목 전체 선택 / 조회 목록 전체 선택)
                col_qs1, col_qs2 = st.columns(2)
                with col_qs1:
                    if st.button(
                        f"⚠️ 개정 감지 항목 전체 선택 ({len(flagged_choice_labels)}건)",
                        key="amend_sel_flagged_btn",
                        disabled=(len(flagged_choice_labels) == 0),
                        use_container_width=True,
                    ):
                        st.session_state["status_amend_multiselect"] = flagged_choice_labels
                        st.rerun()
                with col_qs2:
                    if st.button(
                        f"✅ 조회 목록 전체 선택 ({len(all_choice_labels)}건)",
                        key="amend_sel_all_btn",
                        use_container_width=True,
                    ):
                        st.session_state["status_amend_multiselect"] = all_choice_labels
                        st.rerun()

                prev_sel = st.session_state.get("status_amend_multiselect")
                if prev_sel is None:
                    st.session_state["status_amend_multiselect"] = []
                else:
                    st.session_state["status_amend_multiselect"] = [
                        lbl for lbl in prev_sel if lbl in label_to_reg
                    ]

                selected_labels = st.multiselect(
                    "개정 전후 비교할 법령·고시 선택 (1건 또는 여러 건 선택 가능)",
                    options=all_choice_labels,
                    placeholder="비교할 법령·고시를 선택해 주세요",
                    key="status_amend_multiselect",
                )
                selected_regs = [label_to_reg[lbl] for lbl in selected_labels if lbl in label_to_reg]

                include_ai_batch = st.checkbox(
                    "🤖 원문 근거 AI 핵심 변경 요약(Gemini)도 함께 생성 (체크 해제 시 원문 비교표만 즉시 생성 · AI 토큰 0)",
                    value=False,
                    key="amend_include_ai_chk",
                )

                # 일괄 생성 버튼 영역 (신법 DB + 구법 DB 직접 비교 우선)
                if changed_in_filtered:
                    col_b1, col_b2 = st.columns(2)
                    with col_b1:
                        run_selected_batch = st.button(
                            f"⚖️ 선택 항목 DB 비교표 일괄 생성 ({len(selected_regs)}건)",
                            key="amend_run_selected_batch_btn",
                            type="primary",
                            disabled=(len(selected_regs) == 0),
                            use_container_width=True,
                        )
                    with col_b2:
                        run_flagged_batch = st.button(
                            f"🚀 개정 감지 전체 일괄 비교 ({len(changed_in_filtered)}건)",
                            key="amend_run_flagged_batch_btn",
                            use_container_width=True,
                        )
                else:
                    run_selected_batch = st.button(
                        f"⚖️ 선택 항목 신·구법 DB 비교표 일괄 생성 ({len(selected_regs)}건)",
                        key="amend_run_selected_batch_btn",
                        type="primary",
                        disabled=(len(selected_regs) == 0),
                        use_container_width=True,
                    )
                    run_flagged_batch = False

                batch_targets: List[Dict[str, Any]] = []
                if run_selected_batch and selected_regs:
                    batch_targets = selected_regs
                elif run_flagged_batch and changed_in_filtered:
                    batch_targets = changed_in_filtered
                    st.session_state["status_amend_multiselect"] = flagged_choice_labels

                if batch_targets:
                    batch_prog = st.empty()
                    ok_cnt = 0
                    no_prev_db_cnt = 0
                    err_cnt = 0
                    batch_status_map: Dict[str, Tuple[str, str]] = dict(
                        st.session_state.get("amend_item_status_map") or {}
                    )
                    for b_i, b_reg in enumerate(batch_targets, start=1):
                        b_title = str(b_reg.get("title") or "")
                        b_key = str(b_reg.get("doc_key") or "").strip()
                        batch_prog.info(
                            f"⚖️ 신법 DB + 구법 DB 비교표 생성 중 ({b_i}/{len(batch_targets)}): {b_title}"
                        )
                        try:
                            prev_candidates = fetch_previous_regulations_for_law(title=b_title, doc_key=b_key)
                            if not prev_candidates:
                                no_prev_db_cnt += 1
                                batch_status_map[b_key] = ("info", NO_PREVIOUS_DB_NOTICE)
                                continue

                            b_res = compare_current_and_previous_db_regulations(
                                current_reg=b_reg,
                                previous_reg=prev_candidates[0],
                                model_name=selected_model,
                                include_ai_analysis=include_ai_batch,
                                progress_callback=lambda msg, i=b_i, tot=len(batch_targets): batch_prog.info(
                                    f"[{i}/{tot}] {msg}"
                                ),
                            )
                            if b_res["status"] == "ok":
                                ok_cnt += 1
                                batch_status_map.pop(b_key, None)
                            elif b_res["status"] == "no_old_source":
                                no_prev_db_cnt += 1
                                batch_status_map[b_key] = ("info", b_res["message"])
                            else:
                                err_cnt += 1
                                batch_status_map[b_key] = ("error", b_res["message"])
                        except Exception as b_exc:
                            err_cnt += 1
                            batch_status_map[b_key] = ("error", mask_sensitive_text(b_exc))

                    batch_prog.empty()
                    st.session_state["amend_item_status_map"] = batch_status_map

                    summary_parts = [f"완료 {ok_cnt}건"]
                    if no_prev_db_cnt:
                        summary_parts.append(f"구법 DB 미보유 {no_prev_db_cnt}건")
                    if err_cnt:
                        summary_parts.append(f"오류 {err_cnt}건")
                    flash_lvl = "success" if ok_cnt > 0 and err_cnt == 0 else ("warning" if ok_cnt > 0 else "info")
                    st.session_state["revision_action_flash"] = (
                        flash_lvl,
                        f"📊 신·구법 DB 일괄 비교 결과: {' · '.join(summary_parts)} (생성 결과는 Neon DB에 저장됨)",
                    )
                    st.rerun()

                # 선택된 법령·고시별 결과 렌더링 (신법 DB vs 구법 DB 직접 비교 + 구법 차수 선택 드롭다운)
                if not selected_regs:
                    st.info("비교할 법령·고시를 위에서 선택하거나 전체 선택 버튼을 눌러 주세요.")
                else:
                    sel_doc_keys = [str(r.get("doc_key") or "").strip() for r in selected_regs]
                    cached_map = fetch_cached_amendment_analyses_map(sel_doc_keys)
                    item_status_map: Dict[str, Tuple[str, str]] = st.session_state.get("amend_item_status_map") or {}

                    if len(selected_regs) > 1:
                        st.caption(
                            f"📑 선택된 {len(selected_regs)}개 법령·고시별 비교표입니다. "
                            "모바일 가독성을 위해 각 항목을 탭해 펼쳐 확인하세요."
                        )

                    for s_idx, s_reg in enumerate(selected_regs, start=1):
                        s_reg_id = int(s_reg["id"])
                        s_doc_key = str(s_reg.get("doc_key") or "").strip()
                        s_title = str(s_reg.get("title") or "").strip()
                        s_grp = classify_regulation_group(s_reg)
                        s_eff, s_prom = extract_reg_dates(s_reg)
                        s_is_upd = bool(s_reg.get("update_needed"))
                        s_notice = str(s_reg.get("latest_notice") or "").strip()
                        cached_amend = cached_map.get(s_doc_key)
                        prev_db_rows = fetch_previous_regulations_for_law(title=s_title, doc_key=s_doc_key)

                        if cached_amend:
                            c_rows = cached_amend.get("comparison_rows") or []
                            c_rev = sum(1 for r in c_rows if _normalize_change_label(r.get("변경구분", "")) == "개정")
                            c_add = sum(1 for r in c_rows if _normalize_change_label(r.get("변경구분", "")) == "신설")
                            c_del = sum(1 for r in c_rows if _normalize_change_label(r.get("변경구분", "")) == "삭제")
                            exp_badge = f"개정 {c_rev} · 신설 {c_add} · 삭제 {c_del}"
                            exp_icon = "⚖️"
                        elif prev_db_rows:
                            exp_badge = f"구법 DB {len(prev_db_rows)}차수 보유 · 비교 가능"
                            exp_icon = "🕰️"
                        else:
                            exp_badge = "⚠️ 개정 감지 · 구법 DB 없음" if s_is_upd else "구법 DB 미저장"
                            exp_icon = "📜" if s_grp != "KOSHA GUIDE" else "📘"

                        exp_title = f"[{s_idx}] {exp_icon} {s_title} ({s_grp} · {exp_badge})"

                        with st.expander(exp_title, expanded=(len(selected_regs) == 1)):
                            badge_html = ' <span class="update-badge-inline">⚠️ 개정 감지</span>' if s_is_upd else ""
                            st.markdown(f'<div class="reg-h2">{html.escape(s_title)}{badge_html}</div>', unsafe_allow_html=True)
                            st.caption(
                                f"구분: {s_grp} | 🟢 신법 DB 기준: 시행 {s_eff} · 공포 {s_prom} | "
                                f"🕰️ 구법 DB 보유 차수: {len(prev_db_rows)}건"
                            )
                            if s_is_upd and s_notice:
                                st.warning(
                                    f"⚠️ {s_notice}\n\n"
                                    "👉 상단 **[🔄 업데이트 필요 일괄 갱신]**을 실행하면 기존 신법이 구법 DB로 자동 이관되고 "
                                    "최신 신법으로 업데이트되어 바로 비교할 수 있습니다."
                                )

                            # 구법 DB 보유 여부에 따른 비교 차수 선택 및 실행 UI
                            chosen_prev_reg: Optional[Dict[str, Any]] = None
                            if prev_db_rows:
                                prev_ver_labels = [
                                    f"[{pi}] {format_previous_version_choice_label(pr)}"
                                    for pi, pr in enumerate(prev_db_rows, start=1)
                                ]
                                if len(prev_db_rows) > 1:
                                    chosen_prev_lbl = st.selectbox(
                                        "🕰️ 비교할 구법 DB 차수 선택 (기본값: 가장 최근 구법)",
                                        options=prev_ver_labels,
                                        index=0,
                                        key=f"amend_prev_ver_sel_{s_reg_id}",
                                    )
                                    chosen_prev_reg = prev_db_rows[prev_ver_labels.index(chosen_prev_lbl)]
                                else:
                                    chosen_prev_reg = prev_db_rows[0]
                                    st.caption(f"🕰️ 비교 대상 구법 DB: {format_previous_version_choice_label(chosen_prev_reg)}")

                                # 선택한 구법 DB 차수와 신법 DB 원문 직접 비교 버튼
                                prev_mst_s, prev_eff_s, _, _ = extract_reg_meta_fields(chosen_prev_reg)
                                cur_mst_s, cur_eff_s, _, _ = extract_reg_meta_fields(s_reg)
                                expected_sig = (
                                    f"prevdb_{chosen_prev_reg.get('id', '0')}_{prev_mst_s or prev_eff_s}"
                                    f"__VS__curdb_{s_reg.get('id', '0')}_{cur_mst_s or cur_eff_s}"
                                )
                                is_sig_matched = bool(
                                    cached_amend and str(cached_amend.get("comparison_sig") or "") == expected_sig
                                )

                                btn_label_db = (
                                    "🔄 선택한 구법 DB 차수로 재비교"
                                    if is_sig_matched
                                    else "⚖️ 선택한 구법 DB vs 신법 DB 비교표 생성"
                                )
                                if st.button(
                                    btn_label_db,
                                    key=f"amend_db_cmp_btn_{s_reg_id}",
                                    type="secondary" if is_sig_matched else "primary",
                                    use_container_width=True,
                                ):
                                    one_prog = st.empty()
                                    try:
                                        r_db = compare_current_and_previous_db_regulations(
                                            current_reg=s_reg,
                                            previous_reg=chosen_prev_reg,
                                            model_name=selected_model,
                                            include_ai_analysis=include_ai_batch,
                                            progress_callback=lambda msg: one_prog.info(msg),
                                        )
                                        one_prog.empty()
                                        if r_db["status"] == "ok":
                                            st_map = dict(st.session_state.get("amend_item_status_map") or {})
                                            st_map.pop(s_doc_key, None)
                                            st.session_state["amend_item_status_map"] = st_map
                                            st.session_state["revision_action_flash"] = (
                                                "success",
                                                f"✅ '{s_title}' 신법 DB vs 구법 DB 비교표를 생성해 저장했습니다.",
                                            )
                                            st.rerun()
                                        else:
                                            st.info(r_db["message"])
                                    except Exception as db_cmp_err:
                                        one_prog.empty()
                                        st.error(f"❌ DB 비교표 생성 실패: {mask_sensitive_text(db_cmp_err)}")
                            else:
                                # 구법 DB에 이전 원문이 없는 경우 명확한 안내 + 보조 연혁 API 비교 옵션
                                st.info(NO_PREVIOUS_DB_NOTICE)
                                if _infer_law_api_meta_from_saved_row(s_reg)[0] is not None:
                                    if st.button(
                                        "🌐 보조: 국가법령정보센터 연혁 API에서 직전 차수 조회·비교",
                                        key=f"amend_api_fallback_{s_reg_id}",
                                        use_container_width=True,
                                    ):
                                        api_prog = st.empty()
                                        try:
                                            r_api = run_amendment_comparison_for_regulation(
                                                reg=s_reg,
                                                model_name=selected_model,
                                                include_ai_analysis=include_ai_batch,
                                                progress_callback=lambda msg: api_prog.info(msg),
                                            )
                                            api_prog.empty()
                                            if r_api["status"] == "ok":
                                                st.session_state["revision_action_flash"] = (
                                                    "success",
                                                    f"✅ '{s_title}' 연혁 API 보조 비교표를 생성해 DB에 저장했습니다.",
                                                )
                                                st.rerun()
                                            elif r_api["status"] == "no_old_source":
                                                st.warning(r_api["message"])
                                            else:
                                                st.error(f"❌ {r_api['message']}")
                                        except Exception as api_fb_err:
                                            api_prog.empty()
                                            st.error(f"❌ 연혁 API 보조 비교 실패: {mask_sensitive_text(api_fb_err)}")

                            # DB에 저장된 비교표 및 AI 핵심 변경 요약 결과 렌더링
                            if cached_amend:
                                cached_time_str = _format_checked_timestamp(cached_amend.get("updated_at"))
                                cached_model_str = str(cached_amend.get("model_name") or "-")
                                existing_ai_md = str(cached_amend.get("analysis_markdown") or "").strip()

                                st.caption(f"💾 DB 저장본 로드됨 (생성: {cached_time_str} · {cached_model_str})")

                                comp_rows_cached: List[Dict[str, str]] = cached_amend.get("comparison_rows") or []
                                cnt_rev = sum(1 for r in comp_rows_cached if _normalize_change_label(r.get("변경구분", "")) == "개정")
                                cnt_add = sum(1 for r in comp_rows_cached if _normalize_change_label(r.get("변경구분", "")) == "신설")
                                cnt_del = sum(1 for r in comp_rows_cached if _normalize_change_label(r.get("변경구분", "")) == "삭제")
                                cnt_same = sum(1 for r in comp_rows_cached if _normalize_change_label(r.get("변경구분", "")) == "유지")

                                st.markdown(
                                    f"""
                                    <div class="amend-meta-box">
                                        <div><strong>개정 전(구법 DB):</strong> {html.escape(str(cached_amend.get('old_version_label') or '-'))}</div>
                                        <div><strong>개정 후(신법 DB):</strong> {html.escape(str(cached_amend.get('new_version_label') or '-'))}</div>
                                        <div class="amend-stat-bar">
                                            <span class="diff-badge diff-badge-rev">개정 {cnt_rev}건</span>
                                            <span class="diff-badge diff-badge-add">신설 {cnt_add}건</span>
                                            <span class="diff-badge diff-badge-del">삭제 {cnt_del}건</span>
                                            <span class="diff-badge diff-badge-same">유지 {cnt_same}건</span>
                                        </div>
                                    </div>
                                    """,
                                    unsafe_allow_html=True,
                                )

                                # 1) AI 핵심 변경 요약 (원문·비교표 근거 제한)
                                if existing_ai_md:
                                    st.markdown("**📌 핵심 변경 요약 (원문·비교표 근거 기반)**")
                                    with st.container(border=True):
                                        st.markdown(existing_ai_md)
                                else:
                                    if st.button(
                                        "🤖 이 비교표로 AI 핵심 변경 요약 추가 생성 (Gemini)",
                                        key=f"amend_add_ai_{s_reg_id}",
                                        use_container_width=True,
                                    ):
                                        try:
                                            ai_md_new = generate_amendment_analysis_with_gemini(
                                                title=s_title,
                                                old_label=str(cached_amend.get("old_version_label") or ""),
                                                new_label=str(cached_amend.get("new_version_label") or ""),
                                                comparison_rows=comp_rows_cached,
                                                model_name=selected_model,
                                            )
                                            upsert_amendment_analysis(
                                                doc_key=s_doc_key,
                                                title=s_title,
                                                comparison_sig=str(cached_amend.get("comparison_sig") or ""),
                                                old_version_label=str(cached_amend.get("old_version_label") or ""),
                                                new_version_label=str(cached_amend.get("new_version_label") or ""),
                                                comparison_rows=comp_rows_cached,
                                                analysis_markdown=ai_md_new,
                                                model_name=selected_model,
                                            )
                                            st.session_state["revision_action_flash"] = (
                                                "success",
                                                f"✅ '{s_title}' AI 핵심 변경 요약을 DB에 저장했습니다.",
                                            )
                                            st.rerun()
                                        except Exception as ai_add_err:
                                            st.error(f"❌ AI 분석 생성 실패: {mask_sensitive_text(ai_add_err)}")

                                # 2) 조문·별표별 개정 전후 비교표 (변경된 조문만 보기 기본 ON + 조문/키워드 검색)
                                st.markdown("**📊 조문·별표별 개정 전후 비교표**")
                                col_tg, col_akw = st.columns([1.35, 1.85])
                                with col_tg:
                                    only_changed_articles = st.toggle(
                                        "변경된 조문만 보기",
                                        value=True,
                                        key=f"amend_only_changed_{s_reg_id}",
                                    )
                                with col_akw:
                                    amend_kw = st.text_input(
                                        "조문·키워드 검색",
                                        key=f"amend_kw_filter_{s_reg_id}",
                                        placeholder="조문번호·키워드 검색 (예: 제43조, 규정량, 기한)",
                                        label_visibility="collapsed",
                                    )

                                display_comp_rows = comp_rows_cached
                                if only_changed_articles:
                                    display_comp_rows = [
                                        r for r in display_comp_rows
                                        if _normalize_change_label(r.get("변경구분", "")) in ("개정", "신설", "삭제")
                                    ]
                                if amend_kw.strip():
                                    akw_low = amend_kw.strip().lower()
                                    display_comp_rows = [
                                        r for r in display_comp_rows
                                        if akw_low in " ".join(
                                            [
                                                str(r.get("조문번호") or ""),
                                                _normalize_change_label(r.get("변경구분", "")),
                                                str(r.get("구법") or ""),
                                                str(r.get("신법") or ""),
                                            ]
                                        ).lower()
                                    ]

                                st.caption(
                                    f"표시 중: {len(display_comp_rows)}건 (전체 {len(comp_rows_cached)}건 중)"
                                )
                                st.markdown(
                                    _render_old_new_comparison_table_html(
                                        display_comp_rows,
                                        keyword=amend_kw,
                                        old_col_title="개정 전(구법 DB)",
                                        new_col_title="개정 후(신법 DB)",
                                    ),
                                    unsafe_allow_html=True,
                                )
        except Exception as status_err:
            st.error(
                f"❌ 관련법령 개정현황 조회 실패: {mask_sensitive_text(status_err)}\n\n"
                "👉 `NEON_DATABASE_URL` 설정과 DB 연결 상태를 확인해 주세요."
            )

    # ==========================================================================
    # [탭 2] 빠른 법령·지침 검색 (신법 현행 / 구법 연혁 조회 및 각 DB 저장 · AI 토큰 절약)
    # ==========================================================================
    with tab_quick:
        st.markdown("#### 🔎 키워드 1개로 신법·구법 원문 바로 찾기")
        st.caption("신법(현행) 또는 구법(연혁/이전 법령)을 선택해 실시간 원문을 조회하고 각각 신법 DB / 구법 DB에 저장합니다.")

        search_era_mode = st.radio(
            "조회 기준 선택",
            options=["🟢 신법 (현행)", "🕰️ 구법 (연혁/이전 법령)"],
            horizontal=True,
            key="quick_search_era_mode",
        )

        if search_era_mode == "🕰️ 구법 (연혁/이전 법령)":
            st.caption(
                "국가법령정보센터 연혁 목록(`lsHistory` / `nw=2`)에서 과거 개정 차수(공포일·시행일·공포번호)를 조회하고 "
                "**구법 DB(`previous_regulations`)**에 저장할 수 있습니다."
            )
            with st.form("quick_prev_search_form"):
                prev_keyword = st.text_input(
                    "구법(연혁) 검색 법령·고시명 *",
                    placeholder="예: 산업안전보건법 시행령, 화학물질관리법, 산업안전보건기준에 관한 규칙",
                )
                prev_submitted = st.form_submit_button(
                    "🕰️ 구법(연혁) 차수 목록 조회",
                    type="primary",
                    use_container_width=True,
                )

            if prev_submitted:
                if not prev_keyword.strip():
                    st.warning("연혁을 조회할 법령명 또는 고시명을 입력해 주세요.")
                else:
                    p_prog = st.empty()
                    try:
                        prev_bundle = quick_search_previous_laws(
                            keyword=prev_keyword.strip(),
                            progress_callback=lambda msg: p_prog.info(msg),
                        )
                        p_prog.empty()
                        st.session_state["quick_prev_search_result"] = prev_bundle
                        st.session_state["loaded_prev_law_preview"] = None
                    except Exception as prev_err:
                        p_prog.empty()
                        st.error(f"❌ 구법(연혁) 조회 실패: {mask_sensitive_text(prev_err)}")

            p_res = st.session_state.get("quick_prev_search_result")
            if p_res:
                p_kw = p_res["keyword"]
                p_items: List[Dict[str, Any]] = p_res.get("items") or []
                p_errors: List[str] = p_res.get("errors") or []
                p_logs: List[str] = p_res.get("logs") or []

                st.divider()
                st.markdown(f"#### 🕰️ 구법(연혁) 조회 결과 — `{p_kw}` ({len(p_items)}건)")
                st.caption(f"조회 시각: {p_res.get('searched_at', '-')} · AI 토큰 사용량: 0")

                for err_l in p_errors:
                    st.warning(err_l)

                if not p_items:
                    st.info(
                        f"'{p_kw}'에 대해 조회된 연혁(구법) 차수가 없습니다.\n\n"
                        "- 정확한 법령명(예: `산업안전보건법 시행령`)으로 다시 검색해 보시거나 `LAW_API_OC` 설정을 확인해 주세요."
                    )
                else:
                    prev_tbl = [
                        {
                            "순번": it.get("seq_no", str(i)),
                            "법령·고시명": it["title"],
                            "소관부처": it.get("ministry", "-"),
                            "제개정구분": it.get("rev_type", "-"),
                            "법령종류": it["category"],
                            "공포번호": f"제{it['promulgation_no']}호" if it.get("promulgation_no") else "-",
                            "공포일자": it.get("promulgation_date", "-"),
                            "시행일자": it["effective_date"],
                            "MST": it.get("mst_id") or "(미추출)",
                        }
                        for i, it in enumerate(p_items, start=1)
                    ]
                    st.dataframe(
                        prev_tbl,
                        use_container_width=True,
                        hide_index=True,
                    )

                    # 특정 구법 차수 선택 → 본문 불러오기 → 구법 DB 저장
                    st.markdown("##### 📖 구법 차수 선택 · 본문 확인 및 구법 DB 저장")
                    prev_choice_labels = [
                        f"[{i}] {it['title']} | 공포 {it.get('promulgation_date', '-')} · 시행 {it['effective_date']} "
                        f"({it['promulgation_info']} · {it.get('rev_type', '연혁')} · MST {it.get('mst_id') or '보조조회'})"
                        for i, it in enumerate(p_items, start=1)
                    ]
                    chosen_prev_lbl = st.selectbox(
                        "확인·저장할 구법 차수 선택 (최신 공포일순)",
                        options=prev_choice_labels,
                        index=0,
                        key="quick_prev_select_ver",
                    )
                    chosen_prev_item = dict(p_items[prev_choice_labels.index(chosen_prev_lbl)])

                    prev_memo_input = st.text_input(
                        "📝 구법 DB 저장 메모 / 태그 (선택)",
                        key=f"quick_prev_memo_{chosen_prev_item['id']}",
                        placeholder="예: 2024년 개정 전 비교용 구법 원문",
                    )

                    col_pl, col_ps = st.columns(2)
                    with col_pl:
                        load_prev_btn = st.button(
                            "📖 선택한 구법 본문 불러오기",
                            key=f"quick_prev_load_btn_{chosen_prev_item['id']}",
                            use_container_width=True,
                        )
                    with col_ps:
                        save_prev_btn = st.button(
                            "💾 구법 DB에 저장",
                            key=f"quick_prev_save_btn_{chosen_prev_item['id']}",
                            type="primary",
                            use_container_width=True,
                        )

                    if load_prev_btn:
                        try:
                            if not chosen_prev_item.get("mst_id"):
                                chosen_prev_item["mst_id"] = _resolve_mst_for_history_item(chosen_prev_item)
                            if not chosen_prev_item.get("mst_id"):
                                st.warning(
                                    "선택한 연혁 항목에서 법령일련번호(MST)를 추출하지 못해 본문을 불러올 수 없습니다. "
                                    "하단 '구법 연혁 API 호출 로그'에서 MST 추출 여부를 확인해 주세요."
                                )
                            else:
                                with st.spinner(
                                    f"'{chosen_prev_item['title']}' (MST {chosen_prev_item['mst_id']}) 구법 본문을 불러오는 중..."
                                ):
                                    loaded_text = collect_full_regulation_text_for_save(chosen_prev_item)
                                st.session_state["loaded_prev_law_preview"] = {
                                    "item": chosen_prev_item,
                                    "full_text": loaded_text,
                                }
                                st.success(f"✅ 구법 본문 로드 완료! ({len(loaded_text):,}자)")
                        except Exception as lp_err:
                            st.error(f"❌ 구법 본문 조회 실패: {mask_sensitive_text(lp_err)}")

                    if save_prev_btn:
                        try:
                            if not chosen_prev_item.get("mst_id"):
                                chosen_prev_item["mst_id"] = _resolve_mst_for_history_item(chosen_prev_item)
                            if not chosen_prev_item.get("mst_id"):
                                raise RuntimeError("선택한 구법 차수의 MST(법령일련번호)를 확인하지 못했습니다.")

                            cached_prev_preview = st.session_state.get("loaded_prev_law_preview")
                            if (
                                cached_prev_preview
                                and cached_prev_preview.get("item", {}).get("mst_id") == chosen_prev_item.get("mst_id")
                                and cached_prev_preview.get("full_text")
                            ):
                                full_prev_text = cached_prev_preview["full_text"]
                            else:
                                with st.spinner(
                                    f"'{chosen_prev_item['title']}' (MST {chosen_prev_item['mst_id']}) 구법 원문 수집 및 구법 DB 저장 중..."
                                ):
                                    full_prev_text = collect_full_regulation_text_for_save(chosen_prev_item)
                                st.session_state["loaded_prev_law_preview"] = {
                                    "item": chosen_prev_item,
                                    "full_text": full_prev_text,
                                }

                            doc_key_prev = build_regulation_doc_key(chosen_prev_item)
                            prom_combined_prev = (
                                f"시행/일자: {chosen_prev_item.get('effective_date', '-')} | "
                                f"번호: {chosen_prev_item.get('promulgation_info', '-')}"
                            )
                            prev_saved_id, prev_char_len = upsert_previous_regulation(
                                source=str(chosen_prev_item.get("source") or "국가법령정보센터(연혁)"),
                                category=str(chosen_prev_item.get("category") or ""),
                                doc_key=doc_key_prev,
                                title=str(chosen_prev_item.get("title") or ""),
                                promulgation_info=prom_combined_prev,
                                source_url=str(chosen_prev_item.get("link") or ""),
                                full_text=full_prev_text,
                                user_memo=prev_memo_input,
                                mst=str(chosen_prev_item.get("mst_id") or ""),
                                effective_date=str(chosen_prev_item.get("effective_date") or ""),
                                promulgation_date=str(chosen_prev_item.get("promulgation_date") or ""),
                                promulgation_no=str(chosen_prev_item.get("promulgation_no") or ""),
                                archived_reason="빠른 검색 구법 직접 저장",
                            )
                            st.success(
                                f"✅ 구법 DB(`previous_regulations`)에 저장 완료! "
                                f"(저장된 글자 수: {prev_char_len:,}자 · 구법 DB #{prev_saved_id}) — "
                                "이제 **[📋 관련법령 개정현황]** 탭에서 신법 DB와 바로 비교할 수 있습니다."
                            )
                        except Exception as sp_err:
                            st.error(f"❌ 구법 DB 저장 실패: {mask_sensitive_text(sp_err)}")

                    # 불러온 구법 본문 미리보기 렌더링
                    loaded_prev = st.session_state.get("loaded_prev_law_preview")
                    if loaded_prev and loaded_prev.get("full_text"):
                        lp_item = loaded_prev["item"]
                        lp_text = loaded_prev["full_text"]
                        st.divider()
                        st.markdown(
                            f"**📜 불러온 구법 본문 미리보기:** {lp_item['title']} "
                            f"(시행 {lp_item['effective_date']} · {lp_item['promulgation_info']} · {len(lp_text):,}자)"
                        )
                        lp_sections = _split_regulation_sections(lp_text)
                        if len(lp_sections) > 1:
                            lp_sec_labels = [f"[{i}] {lbl}" for i, (lbl, _) in enumerate(lp_sections, start=1)]
                            chosen_lp_sec = st.selectbox(
                                "🧭 구법 목차 바로가기",
                                options=lp_sec_labels,
                                key=f"prev_preview_sec_{lp_item['id']}",
                            )
                            lp_body = lp_sections[lp_sec_labels.index(chosen_lp_sec)][1]
                            lp_html, _ = _render_formatted_regulation_html(lp_body, keyword=p_kw, wrap_scroll_box=True)
                        else:
                            lp_html, _ = _render_formatted_regulation_html(lp_text, keyword=p_kw, wrap_scroll_box=True)
                        st.markdown(lp_html, unsafe_allow_html=True)

                p_debug: List[Dict[str, Any]] = p_res.get("debug_records") or []
                with st.expander("🧾 구법 연혁 API 호출 로그 보기", expanded=(len(p_items) == 0)):
                    for line in p_logs:
                        st.text(line)
                    if p_debug:
                        st.divider()
                        st.markdown("**🔍 연혁 API 디버그 참고 (OC 마스킹 처리됨)**")
                        for dbg in p_debug:
                            st.markdown(
                                f"- **{dbg.get('api_name', 'API')}** | HTTP `{dbg.get('status_code')}` | {dbg.get('note', '-')}"
                            )
                            st.code(dbg.get("response_preview") or "(응답 없음)", language="text")
        else:
            with st.form("quick_search_form"):
                quick_keyword = st.text_input(
                    "검색 키워드 *",
                    placeholder="예: 톨루엔, 방폭, 국소배기장치, 공정안전보고서",
                )
                st.markdown("**검색 대상 선택**")
                col_f1, col_f2 = st.columns(2)
                with col_f1:
                    filter_law = st.checkbox(
                        "국가법령정보센터 Open API (산안법·화관법·위험물안전관리법 및 시행령·시행규칙)",
                        value=True,
                    )
                with col_f2:
                    filter_kosha = st.checkbox(
                        "공공데이터포털 KOSHA Guide API (안전보건기술지침 · category=7 전용)",
                        value=True,
                    )
                filter_byl = st.checkbox(
                    "국가법령정보센터 별표·서식 (법령·행정규칙 전용 검색: licbyl·admbyl)",
                    value=True,
                )

                quick_submitted = st.form_submit_button(
                    "🔎 신법(현행) 공공데이터 즉시 조회 (AI 미사용)",
                    type="primary",
                    use_container_width=True,
                )

            if quick_submitted:
                if not quick_keyword.strip():
                    st.warning("검색 키워드를 입력해 주세요. (예: 톨루엔, 방폭, 국소배기장치)")
                elif not filter_law and not filter_byl and not filter_kosha:
                    st.warning("검색 대상을 최소 1개 이상 선택해 주세요.")
                else:
                    q_progress = st.empty()
                    try:
                        result_bundle = quick_search_public_sources(
                            keyword=quick_keyword.strip(),
                            include_law=filter_law,
                            include_byl=filter_byl,
                            include_kosha=filter_kosha,
                            kosha_category=KOSHA_GUIDE_CATEGORY_CODE,
                            progress_callback=lambda msg: q_progress.info(msg),
                        )
                        q_progress.empty()
                        st.session_state["quick_search_result"] = result_bundle
                        st.session_state["quick_search_ai_summary"] = None
                    except Exception as q_err:
                        q_progress.empty()
                        st.error(f"❌ 빠른 검색 중 오류가 발생했습니다: {mask_sensitive_text(q_err)}")

            # 신법(현행) 빠른 검색 결과 렌더링
            q_res = st.session_state.get("quick_search_result")
            if q_res:
                q_kw = q_res["keyword"]
                q_items: List[Dict[str, Any]] = q_res["items"]
                q_errors: List[str] = q_res["errors"]
                q_logs: List[str] = q_res["logs"]
                q_debug: List[Dict[str, Any]] = q_res.get("debug_records", [])
                kosha_obsolete_filtered = int(q_res.get("kosha_obsolete_filtered", 0) or 0)
                has_zero_source = (
                    (q_res.get("include_law") and q_res.get("law_count", 0) == 0)
                    or (
                        q_res.get("include_kosha")
                        and q_res.get("kosha_count", 0) == 0
                        and kosha_obsolete_filtered == 0
                    )
                )

                st.divider()
                st.markdown(f"#### 📚 신법(현행) 조회 결과 — `{q_kw}` ({len(q_items)}건)")
                obsolete_cap = f" (폐지 {kosha_obsolete_filtered}건 제외)" if kosha_obsolete_filtered > 0 else ""
                st.caption(
                    f"조회 시각: {q_res['searched_at']} · "
                    f"법령 {q_res.get('law_count', 0)}건 / 별표·서식 {q_res.get('byl_count', 0)}건 / "
                    f"KOSHA 현행 {q_res.get('kosha_count', 0)}건{obsolete_cap} · "
                    "AI 토큰 사용량: 0"
                )

                if q_res.get("include_kosha") and q_res.get("kosha_count", 0) == 0 and kosha_obsolete_filtered > 0:
                    st.info(
                        "검색된 KOSHA GUIDE 중 폐지 항목을 제외했습니다. "
                        "현행 지침이 없거나 키워드를 달리해 검색해 보세요."
                    )

                # 오류 발생 또는 0건 반환 시 디버그 정보(마스킹된 요청 URL·파라미터, HTTP 상태코드, 실제 응답 500자)를 숨기지 않고 출력
                if q_errors or q_debug:
                    exp_label = f"⚠️ API 호출 참고·오류 및 디버그 내역 (오류 {len(q_errors)}건 / 디버그 {len(q_debug)}건)"
                    with st.expander(exp_label, expanded=bool(q_errors) or has_zero_source):
                        for err_line in q_errors:
                            st.warning(err_line)
                        if q_debug:
                            st.markdown("**🔍 API 호출 디버그 상세 (serviceKey·OC 마스킹 처리됨)**")
                            for dbg_idx, dbg in enumerate(q_debug, start=1):
                                st.markdown(f"**[{dbg_idx}] {dbg.get('api_name', 'API')}**")
                                st.markdown(
                                    f"- **HTTP 상태 코드:** `{dbg.get('status_code')}`\n"
                                    f"- **실제 요청 URL:** `{dbg.get('url', '-')}`\n"
                                    f"- **참고:** {dbg.get('note', '-')}"
                                )
                                st.markdown("- **전송한 파라미터 목록:**")
                                st.json(dbg.get("params", {}))
                                st.markdown("- **서버 실제 응답 원문 (앞 500자):**")
                                st.code(dbg.get("response_preview") or "(응답 본문 없음)", language="text")
                                if dbg_idx < len(q_debug):
                                    st.divider()

                if not q_items:
                    st.info(
                        f"'{q_kw}'에 대해 조회된 원문이 없습니다.\n\n"
                        "- 키워드를 더 짧은 단어(예: '방폭', '배기', '탱크')로 바꿔 보시거나, "
                        "위 오류 내역에서 공공 API 키(`LAW_API_OC`, `DATA_GO_KR_API_KEY`) 설정 상태를 확인해 주세요."
                    )
                else:
                    # 1) 한눈에 보는 원문 요약 표
                    table_rows = [
                        {
                            "출처": it["source"],
                            "법령명 / 지침명": it["title"],
                            "원문 링크": it["link"],
                            "구분": it["category"],
                            "시행일 / 제·개정일": it["effective_date"],
                            "공포·지침번호": it["promulgation_info"],
                        }
                        for it in q_items
                    ]
                    st.dataframe(
                        table_rows,
                        use_container_width=True,
                        hide_index=True,
                        column_order=[
                            "출처",
                            "법령명 / 지침명",
                            "원문 링크",
                            "구분",
                            "시행일 / 제·개정일",
                            "공포·지침번호",
                        ],
                        column_config={
                            "원문 링크": st.column_config.LinkColumn(
                                "원문 링크",
                                display_text="원문 보기 🔗",
                                width="small",
                            ),
                        },
                    )

                    # 2) 항목별 상세 조항/발췌 원문 접기(Expander) — 별표·서식 바로가기 및 KOSHA GUIDE 본문/복사 박스 포함
                    st.markdown("##### 📑 항목별 발췌 원문 상세")
                    for idx, it in enumerate(q_items, start=1):
                        matched_annexes: List[Dict[str, str]] = it.get("matched_annexes") or []
                        all_annexes: List[Dict[str, str]] = it.get("all_annexes") or []
                        is_kosha_guide = bool(it.get("is_kosha_guide"))
                        guide_code = str(it.get("guide_code") or "").strip()

                        if is_kosha_guide and guide_code:
                            extra_badge = f" · 📘 {guide_code}"
                        elif matched_annexes:
                            extra_badge = f" · 📎 별표 일치 {len(matched_annexes)}건"
                        elif all_annexes:
                            extra_badge = f" · 📂 별표 {len(all_annexes)}건"
                        else:
                            extra_badge = ""

                        exp_title = f"[{idx}] {it['title']} ({it['category']} · {it['effective_date']}{extra_badge})"

                        with st.expander(exp_title, expanded=(idx == 1)):
                            if is_kosha_guide:
                                pure_title = str(it.get("pure_title") or it["title"]).strip()
                                body_full = str(it.get("body_full") or "").strip()
                                rel_kw = str(it.get("related_keywords") or "").strip()

                                # 1) 지침코드 배지 및 지침명
                                if guide_code:
                                    st.markdown(f"**📘 지침코드:** `{guide_code}`  |  **구분:** `KOSHA GUIDE`")
                                else:
                                    st.markdown("**📘 구분:** `KOSHA GUIDE` (지침코드 미표기)")
                                st.markdown(f"**지침명:** {pure_title}")
                                st.markdown(
                                    f"- **출처:** {it['source']} | **제·개정일:** {it['effective_date']}\n"
                                    f"- **신규 산업안전포털 KOSHA GUIDE 검색:** [바로가기 🔗]({it['link']})"
                                )

                                # 2) 포털 이동 후 1초 만에 붙여넣기 검색할 수 있는 지침명 복사 코드블록
                                st.caption("📋 아래 우측 복사 버튼으로 지침명을 복사한 뒤 산업안전포털에서 바로 검색하세요:")
                                st.code(pure_title, language=None)

                                # 3) 링크 이동 없이 앱 안에서 바로 읽는 핵심 본문 전체 내용 (독립 스크롤 + ASCII 표 정리 + 하이라이트)
                                st.divider()
                                st.markdown("**📄 KOSHA GUIDE 본문 내용 (API 원문 전체)**")
                                if body_full:
                                    kosha_html, _ = _render_formatted_regulation_html(body_full, keyword=q_kw, wrap_scroll_box=True)
                                    st.markdown(kosha_html, unsafe_allow_html=True)
                                else:
                                    st.info("API에서 내려준 본문 텍스트가 비어 있습니다. 위 포털 링크에서 지침명을 붙여넣어 PDF 원문을 확인하세요.")
                                if rel_kw:
                                    st.caption(f"🏷️ 연관 키워드: {rel_kw}")
                            else:
                                st.markdown(
                                    f"- **출처:** {it['source']} | **제·개정 구분:** {it['rev_type']}\n"
                                    f"- **시행일 / 제·개정일:** {it['effective_date']} | **공포·지침번호:** {it['promulgation_info']}\n"
                                    f"- **공식 원문 링크:** [바로가기 🔗]({it['link']})"
                                )

                                # [관련 별표·서식 바로가기] 키워드가 별표제목/별표내용에 일치하면 최상단에 우선 표시
                                if matched_annexes:
                                    st.divider()
                                    st.markdown(f"**📎 [관련 별표·서식 바로가기] ({len(matched_annexes)}건 일치)**")
                                    for ax in matched_annexes:
                                        link_parts = []
                                        if ax.get("pdf_link"):
                                            link_parts.append(f"📄 [PDF 보기]({ax['pdf_link']})")
                                        if ax.get("hwp_link"):
                                            link_parts.append(f"📝 [HWP 다운로드]({ax['hwp_link']})")
                                        links_str = f" — {' | '.join(link_parts)}" if link_parts else ""
                                        st.markdown(f"- **{ax['label']}**{links_str}")
                                        if ax.get("snippet"):
                                            st.caption(ax["snippet"])

                                st.divider()
                                excerpt_html, _ = _render_formatted_regulation_html(it["excerpt"], keyword=q_kw, wrap_scroll_box=True)
                                st.markdown(excerpt_html, unsafe_allow_html=True)

                                # 이미지형 별표 등으로 텍스트 매칭이 안 되더라도 직접 찾을 수 있게 전체 별표·서식 목록 토글 제공
                                if all_annexes:
                                    st.divider()
                                    show_all_annex = st.toggle(
                                        f"📂 전체 별표·서식 목록 펼치기 ({len(all_annexes)}건 · PDF/HWP 바로가기)",
                                        value=False,
                                        key=f"toggle_all_annex_{idx}_{it.get('id', idx)}",
                                    )
                                    if show_all_annex:
                                        for ax_i, ax in enumerate(all_annexes, start=1):
                                            link_parts = []
                                            if ax.get("pdf_link"):
                                                link_parts.append(f"📄 [PDF 보기]({ax['pdf_link']})")
                                            if ax.get("hwp_link"):
                                                link_parts.append(f"📝 [HWP 다운로드]({ax['hwp_link']})")
                                            links_str = f" — {' | '.join(link_parts)}" if link_parts else " — (파일 링크 미제공)"
                                            st.markdown(f"{ax_i}. **{ax['label']}**{links_str}")

                            # [공통] 개별 항목 신법 DB 저장 영역 (법령·고시는 lawService.do/admrulService.do로 전체 조문+별표 수집 후 저장)
                            st.divider()
                            st.markdown("**💾 이 항목 전체 원문을 신법 DB(`saved_regulations`)에 저장**")
                            col_m, col_sbtn = st.columns([2.2, 1.3])
                            with col_m:
                                item_memo = st.text_input(
                                    "현장 메모 / 태그 (선택)",
                                    key=f"reg_memo_{idx}_{it.get('id', idx)}",
                                    placeholder="예: 여수공장 톨루엔 반응기 적용, PSM 필수",
                                    label_visibility="collapsed",
                                )
                            with col_sbtn:
                                if st.button(
                                    "💾 신법 DB에 저장",
                                    key=f"reg_save_btn_{idx}_{it.get('id', idx)}",
                                    use_container_width=True,
                                ):
                                    try:
                                        with st.spinner("실제 전체 원문(조문·별표·지침)을 수집해 신법 DB에 저장 중..."):
                                            full_doc_text = collect_full_regulation_text_for_save(it)
                                            doc_key = build_regulation_doc_key(it)
                                            prom_combined = (
                                                f"시행/일자: {it.get('effective_date', '-')} | "
                                                f"번호: {it.get('promulgation_info', '-')}"
                                            )
                                            saved_id, char_len = upsert_saved_regulation(
                                                source=str(it.get("source") or ""),
                                                category=str(it.get("category") or ""),
                                                doc_key=doc_key,
                                                title=str(it.get("title") or ""),
                                                promulgation_info=prom_combined,
                                                source_url=str(it.get("link") or ""),
                                                full_text=full_doc_text,
                                                user_memo=item_memo,
                                                mst=str(it.get("mst_id") or ""),
                                                effective_date=str(it.get("effective_date") or ""),
                                            )
                                        st.success(
                                            f"✅ 신법 DB에 원문 저장 완료! (저장된 글자 수: {char_len:,}자 · 신법 DB #{saved_id})"
                                        )
                                    except Exception as save_err:
                                        st.error(f"❌ 신법 DB 저장 실패: {mask_sensitive_text(save_err)}")

                # 3) 선택적 후속 액션: [선택 항목 신법 DB 일괄 저장] & [AI 핵심 요약] & [현장 법규 검토 이어가기]
                st.divider()
                st.markdown("##### ⚡ 다음 작업 선택 (원할 때만 실행)")

                selected_items: List[Dict[str, Any]] = []
                if q_items:
                    item_label_map = {
                        f"[{i}] {it['title']} ({it['category']})": it
                        for i, it in enumerate(q_items, start=1)
                    }
                    all_labels = list(item_label_map.keys())
                    chosen_labels = st.multiselect(
                        "일괄 저장 / AI 핵심 요약에 포함할 원문 항목 선택",
                        options=all_labels,
                        default=all_labels[:5],
                        help="선택한 항목만 신법 DB에 일괄 저장하거나 Gemini로 요약합니다.",
                    )
                    selected_items = [item_label_map[lbl] for lbl in chosen_labels]

                    batch_memo = st.text_input(
                        "📝 일괄 저장 공통 메모 / 태그 (선택)",
                        key="quick_batch_save_memo",
                        placeholder="예: 국소배기장치 현장점검 참고자료",
                    )
                    if st.button(
                        f"💾 선택 항목 신법 DB 일괄 저장 ({len(selected_items)}건)",
                        disabled=(len(selected_items) == 0),
                        use_container_width=True,
                    ):
                        batch_progress = st.empty()
                        saved_ok = 0
                        total_chars = 0
                        failed_msgs: List[str] = []
                        for b_idx, b_item in enumerate(selected_items, start=1):
                            batch_progress.info(
                                f"💾 전체 원문 수집 및 신법 DB 저장 중 ({b_idx}/{len(selected_items)}): {b_item['title']}"
                            )
                            try:
                                full_doc_text = collect_full_regulation_text_for_save(b_item)
                                doc_key = build_regulation_doc_key(b_item)
                                prom_combined = (
                                    f"시행/일자: {b_item.get('effective_date', '-')} | "
                                    f"번호: {b_item.get('promulgation_info', '-')}"
                                )
                                _, char_len = upsert_saved_regulation(
                                    source=str(b_item.get("source") or ""),
                                    category=str(b_item.get("category") or ""),
                                    doc_key=doc_key,
                                    title=str(b_item.get("title") or ""),
                                    promulgation_info=prom_combined,
                                    source_url=str(b_item.get("link") or ""),
                                    full_text=full_doc_text,
                                    user_memo=batch_memo,
                                    mst=str(b_item.get("mst_id") or ""),
                                    effective_date=str(b_item.get("effective_date") or ""),
                                )
                                saved_ok += 1
                                total_chars += char_len
                            except Exception as b_err:
                                failed_msgs.append(f"- {b_item['title']}: {mask_sensitive_text(b_err)}")
                        batch_progress.empty()
                        if saved_ok > 0:
                            st.success(
                                f"✅ 신법 DB에 원문 저장 완료! 총 {saved_ok}건 저장 (합계 {total_chars:,}자) — "
                                "[📚 저장된 원문 보관함] 탭에서 바로 열람할 수 있습니다."
                            )
                        if failed_msgs:
                            st.warning("일부 항목 저장 실패:\n" + "\n".join(failed_msgs))

                col_ai, col_next = st.columns(2)
                with col_ai:
                    ai_btn_disabled = len(selected_items) == 0
                    if st.button(
                        "🤖 선택 항목 AI 핵심 요약 (Gemini)",
                        type="primary",
                        disabled=ai_btn_disabled,
                        use_container_width=True,
                    ):
                        try:
                            ai_summary = summarize_quick_search_with_gemini(
                                keyword=q_kw,
                                selected_items=selected_items,
                                model_name=selected_model,
                            )
                            st.session_state["quick_search_ai_summary"] = ai_summary
                            st.success("✅ 선택한 원문 기반 AI 핵심 요약이 완료되었습니다!")
                        except Exception as ai_err:
                            st.error(f"❌ AI 핵심 요약 실패: {ai_err}")

                with col_next:
                    if st.button(
                        "➡️ 이 키워드로 현장 법규 검토 이어가기",
                        use_container_width=True,
                    ):
                        st.session_state["pending_review_keyword"] = q_kw
                        st.session_state["switch_to_review_tab"] = True
                        st.rerun()

                # AI 요약 결과가 생성되어 있으면 아래에 표시
                q_ai_summary = st.session_state.get("quick_search_ai_summary")
                if q_ai_summary:
                    st.markdown("#### ✨ 선택 항목 AI 핵심 요약 (원문 근거)")
                    with st.container(border=True):
                        st.markdown(q_ai_summary)

                with st.expander("🧾 공공 API 호출 상세 로그 보기", expanded=False):
                    for log_line in q_logs:
                        st.text(log_line)

    # ==========================================================================
    # [탭 2] 신규 법규 검토 (필수 조건 완화: 화학물질명/키워드 1개만 입력해도 실행 가능)
    # ==========================================================================
    with tab_review:
        today_kst: date = datetime.now(KST).date()

        prefill_notice = st.session_state.pop("review_prefill_notice", None)
        if prefill_notice:
            st.success(
                f"✅ 빠른 검색 키워드 **'{prefill_notice}'**이(가) 아래 입력란에 자동 반영되었습니다. "
                "고객사명·취급량·공정 개요는 비워 두셔도 바로 실행할 수 있습니다."
            )

        with st.form("review_input_form"):
            st.markdown("#### 📋 현장 검토 조건 입력")
            st.caption("필수 입력은 **화학물질명(CAS No) 또는 검토 키워드** 1개뿐입니다. 나머지 항목은 비워도 실행·저장됩니다.")

            col_c, col_d = st.columns([2, 1.2])
            with col_c:
                client_name = st.text_input(
                    "고객사명 (선택)",
                    placeholder="비워도 실행 가능 (DB 저장 시 '미지정(단독 검색)' 처리)",
                )
            with col_d:
                review_date = st.date_input("검토 일자", value=today_kst)

            chemical_name = st.text_input(
                "화학물질명 (CAS No) 또는 검토 키워드 *",
                key="review_chemical_input",
                placeholder="예: 톨루엔 (CAS No. 108-88-3), 방폭, 국소배기장치",
            )
            handling_volume = st.text_input(
                "일일 / 보유 취급량 (선택)",
                placeholder="선택 입력 · 예: 일일 취급량 1,200kg / 최대 보유량 20톤",
            )
            process_overview = st.text_area(
                "공정 개요 (선택)",
                height=115,
                placeholder=(
                    "선택 입력 · 예: 옥외저장탱크에서 펌프 이송 후 실내 혼합조(3,000L) 투입, 65℃ 가열 교반.\n"
                    "비워 두어도 입력한 물질명/키워드 기준으로 3대 법령·KOSHA Guide를 검토합니다."
                ),
            )

            submitted = st.form_submit_button(
                "🚀 법규 검토 실행 (3단계 파이프라인)",
                type="primary",
                use_container_width=True,
            )

        if submitted:
            if not chemical_name.strip():
                st.warning("필수 항목인 **화학물질명(CAS No) 또는 검토 키워드**를 입력해 주세요.")
            else:
                review_date_str = review_date.isoformat()
                safe_client_name = client_name.strip() or "미지정(단독 검색)"
                safe_handling_volume = handling_volume.strip() or "미입력"
                safe_process_overview = process_overview.strip() or "미입력"
                raw_process_for_search = process_overview.strip()

                progress_area = st.empty()

                try:
                    # [1단계] 국가법령정보센터 Open API 법령 검색
                    law_raw_text, law_logs = module1_search_public_laws(
                        chemical_name=chemical_name.strip(),
                        process_overview=raw_process_for_search,
                        progress_callback=lambda msg: progress_area.info(msg),
                    )

                    # [2단계] KOSHA Guide 검색
                    kosha_raw_text, kosha_logs = module2_search_kosha_guides(
                        chemical_name=chemical_name.strip(),
                        process_overview=raw_process_for_search,
                        progress_callback=lambda msg: progress_area.info(msg),
                    )

                    combined_raw_data = f"{law_raw_text}\n\n{kosha_raw_text}"
                    progress_area.empty()

                    # [3단계] Gemini API를 통한 원문 기반 보고서 및 대비표 생성
                    report_md = module3_generate_grounded_report(
                        client_name=safe_client_name,
                        review_date=review_date_str,
                        chemical_name=chemical_name.strip(),
                        handling_volume=safe_handling_volume,
                        process_overview=safe_process_overview,
                        raw_public_data=combined_raw_data,
                        model_name=selected_model,
                    )

                    # 결과를 session_state에 보관 (DB 저장 버튼을 눌러도 화면이 초기화되지 않도록)
                    st.session_state["latest_review"] = {
                        "client_name": safe_client_name,
                        "review_date": review_date_str,
                        "chemical_name": chemical_name.strip(),
                        "handling_volume": safe_handling_volume,
                        "process_overview": safe_process_overview,
                        "raw_public_data": combined_raw_data,
                        "collection_logs": law_logs + kosha_logs,
                        "report_markdown": report_md,
                        "model_name": selected_model,
                        "saved_id": None,
                    }
                    st.success("✅ 3단계 공공데이터 교차 검토가 완료되었습니다!")

                except Exception as run_err:
                    progress_area.empty()
                    st.error(f"❌ 검토 실행 중 오류가 발생했습니다:\n\n{run_err}")

        # 생성된 결과 출력 및 Neon DB 저장 UI
        latest = st.session_state.get("latest_review")
        if latest:
            st.divider()
            st.markdown(f"#### 📄 교차 검토 보고서 — `{latest['client_name']}`")
            st.caption(
                f"검토 일자: {latest['review_date']} | 물질/키워드: {latest['chemical_name']} | "
                f"정리 엔진: {latest['model_name']}"
            )

            col_save, col_dl = st.columns(2)
            with col_save:
                is_saved = latest.get("saved_id") is not None
                btn_label = f"✅ Neon 저장 완료 (#{latest['saved_id']})" if is_saved else "💾 Neon DB에 저장"
                if st.button(btn_label, type="primary", disabled=is_saved, use_container_width=True):
                    try:
                        with st.spinner("Neon PostgreSQL DB에 저장하는 중..."):
                            new_id = insert_compliance_log(
                                client_name=latest["client_name"],
                                review_date=latest["review_date"],
                                chemical_name=latest["chemical_name"],
                                handling_volume=latest["handling_volume"],
                                process_overview=latest["process_overview"],
                                raw_public_data=latest["raw_public_data"],
                                report_markdown=latest["report_markdown"],
                            )
                        st.session_state["latest_review"]["saved_id"] = new_id
                        st.success(f"🗂️ [{latest['client_name']} / {latest['review_date']}] 저장 완료 (ID: #{new_id})")
                        st.rerun()
                    except Exception as db_err:
                        st.error(
                            f"❌ Neon DB 저장 실패: {db_err}\n\n"
                            "👉 `.streamlit/secrets.toml`의 `NEON_DATABASE_URL` 접속 문자열과 인터넷 연결을 확인해 주세요."
                        )

            with col_dl:
                safe_name = re.sub(r"[^\w가-힣-]", "_", latest["client_name"])
                st.download_button(
                    label="📥 마크다운(.md) 저장",
                    data=latest["report_markdown"].encode("utf-8"),
                    file_name=f"공공데이터법규검토_{safe_name}_{latest['review_date']}.md",
                    mime="text/markdown",
                    use_container_width=True,
                )

            with st.container(border=True):
                st.markdown(latest["report_markdown"])

            with st.expander("📦 1·2단계 공공 API 수집 로그 및 원문 데이터 확인하기 (근거 대조용)", expanded=False):
                st.markdown("**수집 처리 로그**")
                for line in latest.get("collection_logs", []):
                    st.text(line)
                st.divider()
                st.markdown("**Gemini에 주입된 공공데이터 원문**")
                st.code(latest.get("raw_public_data", ""), language="text")

    # ==========================================================================
    # [탭 4] 저장된 원문 보관함 (신법 DB / 구법 DB 구분 조회 · 열람 · 삭제)
    # ==========================================================================
    with tab_vault:
        st.markdown("#### 📚 저장된 원문 보관함 (신법 DB · 구법 DB)")
        st.caption("외부 API 호출 없이 Neon DB에 분리 보관된 신법(현행) 원문과 구법(연혁·이관) 원문을 즉시 열람·관리합니다.")

        vault_db_mode = st.radio(
            "보관함 DB 선택",
            options=["🟢 신법 DB (현행 원문)", "🕰️ 구법 DB (연혁·이관 원문)"],
            horizontal=True,
            key="vault_db_mode_radio",
        )
        is_prev_vault = vault_db_mode.startswith("🕰️")

        col_vf, col_vk, col_vr = st.columns([1.4, 2.2, 0.9])
        with col_vf:
            vault_cat = st.selectbox(
                "구분 필터",
                options=["전체", "법령", "법", "시행령", "시행규칙", "고시·행정규칙", "KOSHA GUIDE"],
                index=0,
                key="vault_cat_select",
                label_visibility="collapsed",
            )
        with col_vk:
            vault_search = st.text_input(
                "보관함 검색",
                key="vault_search_input",
                placeholder="법령·지침명, 내 메모, 본문 키워드 검색",
                label_visibility="collapsed",
            )
        with col_vr:
            st.button("🔄 새로고침", key="vault_refresh_btn", use_container_width=True)

        try:
            if is_prev_vault:
                prev_rows = fetch_previous_regulations(
                    category_filter=vault_cat,
                    search_keyword=vault_search,
                    limit=100,
                )
                if not prev_rows:
                    st.info(
                        "구법 DB(`previous_regulations`)에 저장된 원문이 없습니다.\n\n"
                        "👉 **[🔎 빠른 법령·지침 검색 → 구법]**에서 이전 차수를 저장하거나, "
                        "신법 DB 개정 업데이트 시 기존 신법이 자동으로 이관됩니다."
                    )
                else:
                    st.caption(f"🕰️ 구법 DB에 총 {len(prev_rows)}건의 구법 원문이 보관되어 있습니다.")
                    for preg in prev_rows:
                        p_title = str(preg.get("title") or "제목 없음")
                        p_cat = str(preg.get("category") or "-")
                        p_full = str(preg.get("full_text") or "")
                        p_eff, p_prom = extract_reg_dates(preg)
                        p_reason = str(preg.get("archived_reason") or "").strip()
                        reason_tag = f" · {p_reason}" if p_reason else ""
                        header_text = (
                            f"🕰️ {p_title} (시행 {p_eff} · 공포 {p_prom} · {p_cat} · {len(p_full):,}자{reason_tag})"
                        )
                        with st.expander(header_text, expanded=False):
                            _render_saved_regulation_detail(
                                reg=preg,
                                key_prefix="vault_prev",
                                initial_kw=vault_search,
                                show_delete=True,
                                is_previous_db=True,
                            )
            else:
                saved_rows = fetch_saved_regulations(
                    category_filter=vault_cat,
                    search_keyword=vault_search,
                    limit=80,
                )
                vault_update_needed = [r for r in saved_rows if bool(r.get("update_needed"))]

                col_vc, col_vu = st.columns(2)
                with col_vc:
                    if st.button("🔍 지금 개정 여부 확인", key="vault_manual_check_btn", use_container_width=True):
                        v_prog = st.empty()
                        try:
                            v_res = check_saved_regulations_for_updates(
                                force_all=True,
                                progress_callback=lambda msg: v_prog.info(msg),
                            )
                            v_prog.empty()
                            st.session_state["revision_action_flash"] = (
                                "warning" if v_res["updates_found"] > 0 else "success",
                                f"개정 점검 완료: {v_res['checked']}건 확인 · DB 업데이트 필요 {v_res['updates_found']}건",
                            )
                            st.rerun()
                        except Exception as v_chk_err:
                            v_prog.empty()
                            st.error(f"❌ 개정 여부 확인 실패: {mask_sensitive_text(v_chk_err)}")
                with col_vu:
                    if st.button(
                        f"🔄 업데이트 필요 일괄 갱신 ({len(vault_update_needed)}건)",
                        key="vault_batch_refresh_btn",
                        type="primary" if vault_update_needed else "secondary",
                        disabled=(len(vault_update_needed) == 0),
                        use_container_width=True,
                    ):
                        _run_batch_refresh_updated_regulations(vault_update_needed)

                if not saved_rows:
                    st.info(
                        "조건에 맞는 저장된 신법 원문이 없습니다.\n\n"
                        "👉 [🔎 빠른 법령·지침 검색 → 신법]에서 원하는 법령·고시·KOSHA GUIDE의 **[💾 신법 DB에 저장]** 버튼을 눌러 보관함을 채워 보세요."
                    )
                else:
                    upd_note = f" · ⚠️ DB 업데이트 필요 {len(vault_update_needed)}건" if vault_update_needed else ""
                    st.caption(f"🟢 신법 DB에 총 {len(saved_rows)}건의 원문이 보관되어 있습니다.{upd_note}")
                    for reg in saved_rows:
                        reg_title = str(reg.get("title") or "제목 없음")
                        reg_cat = str(reg.get("category") or "-")
                        reg_full = str(reg.get("full_text") or "")
                        reg_memo = str(reg.get("user_memo") or "")
                        is_upd = bool(reg.get("update_needed"))

                        icon = "📘" if "KOSHA" in reg_cat.upper() or "KOSHA" in str(reg.get("source") or "").upper() else "📜"
                        upd_prefix = "⚠️ [DB 업데이트 필요] " if is_upd else ""
                        memo_tag = f" · 🏷️ {reg_memo[:18]}" if reg_memo else ""
                        header_text = f"{upd_prefix}{icon} {reg_title} ({reg_cat} · {len(reg_full):,}자{memo_tag})"

                        with st.expander(header_text, expanded=False):
                            _render_saved_regulation_detail(
                                reg=reg,
                                key_prefix="vault",
                                initial_kw=vault_search,
                                show_delete=True,
                                is_previous_db=False,
                            )
        except Exception as vault_err:
            st.error(
                f"❌ 원문 보관함 조회 실패: {mask_sensitive_text(vault_err)}\n\n"
                "👉 `NEON_DATABASE_URL` 설정과 DB 연결 상태를 확인해 주세요."
            )

    # ==========================================================================
    # [탭 4] Neon DB 저장 이력 조회 (고객사별 과거 보고서 스마트폰 열람)
    # ==========================================================================
    with tab_history:
        st.markdown("#### 🗂️ 고객사별 저장 이력 (Neon PostgreSQL)")
        col_s, col_r = st.columns([3, 1.2])
        with col_s:
            search_kw = st.text_input(
                "고객사명 검색",
                placeholder="고객사 이름 일부 입력 (비우면 최근 30건 조회)",
                label_visibility="collapsed",
            )
        with col_r:
            st.button("🔄 새로고침", use_container_width=True)

        try:
            records = fetch_compliance_logs(search_client=search_kw, limit=30)
            if not records:
                st.info("저장된 검토 이력이 없습니다. [신규 법규 검토] 탭에서 보고서를 생성하고 저장해 보세요.")
            else:
                st.caption(f"총 {len(records)}건이 조회되었습니다.")
                for rec in records:
                    title = f"📅 {rec['review_date']} | 🏢 {rec['client_name']} — {rec['chemical_name']}"
                    with st.expander(title, expanded=False):
                        st.markdown(f"- **일일/보유 취급량:** {rec.get('handling_volume', '-')}")
                        st.markdown(f"- **공정 개요:** {rec.get('process_overview', '-')}")
                        st.divider()
                        st.markdown(rec.get("report_markdown", ""))
                        st.divider()
                        if st.button("🗑️ 이 이력 삭제", key=f"del_neon_{rec['id']}", use_container_width=True):
                            try:
                                delete_compliance_log(int(rec["id"]))
                                st.success("삭제되었습니다.")
                                st.rerun()
                            except Exception as del_err:
                                st.error(f"삭제 실패: {del_err}")
        except Exception as fetch_err:
            st.error(
                f"❌ Neon DB 이력 조회 실패: {fetch_err}\n\n"
                "👉 `NEON_DATABASE_URL` 설정값이 올바른지 확인해 주세요."
            )

    # 빠른 검색 탭에서 [이 키워드로 현장 법규 검토 이어가기] 클릭 시 '신규 법규 검토' 탭으로 자동 전환
    if st.session_state.pop("switch_to_review_tab", False):
        components.html(
            """
            <script>
                try {
                    const tabs = window.parent.document.querySelectorAll('button[data-baseweb="tab"]');
                    for (const t of tabs) {
                        if (t.innerText && t.innerText.includes('신규 법규 검토')) {
                            t.click();
                            break;
                        }
                    }
                } catch (e) {}
            </script>
            """,
            height=0,
        )


# ------------------------------------------------------------------------------
# [블록 11] 앱 진입점 (출근 체크리스트)
# ------------------------------------------------------------------------------
def main() -> None:
    missing = validate_core_secrets()
    if missing:
        st.title("⚙️ 초기 설정이 필요합니다")
        st.error(
            "`.streamlit/secrets.toml` 파일에 아래 필수 항목이 비어 있거나 예시 문구 그대로입니다:\n\n"
            + "\n".join([f"- `{m}`" for m in missing])
        )
        st.info("`.streamlit/secrets.toml` 파일에 실제 값을 입력한 뒤 새로고침(F5)하세요.")
        st.stop()

    if render_login_gate():
        render_main_app()


if __name__ == "__main__":
    main()
