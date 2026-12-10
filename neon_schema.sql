-- ============================================================================
-- Neon (PostgreSQL) SQL Editor에서 실행할 테이블 생성 스크립트
-- 참고: app.py가 DB에 처음 연결될 때 자동으로 이 테이블을 생성하므로,
--       직접 실행하지 않아도 되지만 수동으로 미리 만들어 두고 싶을 때 사용하세요.
-- ============================================================================

CREATE TABLE IF NOT EXISTS compliance_logs (
    id SERIAL PRIMARY KEY,
    client_name TEXT NOT NULL,                     -- 고객사명
    review_date DATE NOT NULL DEFAULT CURRENT_DATE, -- 검토 일자
    chemical_name TEXT NOT NULL,                   -- 화학물질명(CAS No)
    handling_volume TEXT NOT NULL,                 -- 일일/보유 취급량
    process_overview TEXT NOT NULL,                -- 공정 개요
    raw_public_data TEXT,                          -- 1·2단계 공공 API 수집 원문(근거 보관)
    report_markdown TEXT NOT NULL,                 -- 3단계 Gemini 생성 보고서 마크다운
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()  -- 실제 DB 저장 시각
);

CREATE INDEX IF NOT EXISTS idx_compliance_logs_client_date
    ON compliance_logs (client_name, review_date DESC);

-- ============================================================================
-- 법령·고시·KOSHA GUIDE 실제 전체 원문 보관 테이블 (saved_regulations)
-- ============================================================================
CREATE TABLE IF NOT EXISTS saved_regulations (
    id SERIAL PRIMARY KEY,
    source TEXT,                                   -- 출처 (국가법령정보센터 / KOSHA GUIDE 등)
    category TEXT,                                 -- 구분 (법률, 대통령령, 고용노동부령, 고시, KOSHA GUIDE 등)
    doc_key TEXT UNIQUE,                           -- 중복 저장 방지 고유키 (법령ID·일련번호 또는 제목+공포번호)
    title TEXT NOT NULL,                           -- 법령·고시·지침명
    promulgation_info TEXT,                        -- 시행일, 공포·지침번호
    source_url TEXT,                               -- 공식 원문 URL
    full_text TEXT,                                -- 조문·별표·지침 실제 원문 전체 텍스트
    user_memo TEXT,                                -- 현장 참고 개인 메모/태그
    saved_at TIMESTAMP DEFAULT NOW()               -- 저장/업데이트 시각
);

CREATE INDEX IF NOT EXISTS idx_saved_regulations_saved_at
    ON saved_regulations (saved_at DESC);
