CREATE TABLE IF NOT EXISTS web_resources (
    url VARCHAR(255) PRIMARY KEY,
    domain VARCHAR(255),
    title TEXT,
    html_text LONGTEXT,
    created_at DATETIME
);

CREATE TABLE IF NOT EXISTS gold_standard (
    url VARCHAR(255) PRIMARY KEY,
    gold_text LONGTEXT,
    created_at DATETIME,
    FOREIGN KEY (url) REFERENCES web_resources(url) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS parsed_documents (
    url VARCHAR(255) PRIMARY KEY,
    domain VARCHAR(255),
    parsed_text LONGTEXT,
    created_at DATETIME
);

CREATE TABLE IF NOT EXISTS evaluations (
    url VARCHAR(255) PRIMARY KEY,
    domain VARCHAR(255),
    precision_score FLOAT,
    recall_score FLOAT,
    f1 FLOAT
);

CREATE TABLE IF NOT EXISTS judge_evaluations (
    url VARCHAR(255) PRIMARY KEY,
    domain VARCHAR(255),
    judge_score FLOAT
);