CREATE TABLE web_resources (
    url VARCHAR(255) PRIMARY KEY,
    domain VARCHAR(255) NOT NULL,
    title VARCHAR(255),
    html_text LONGTEXT NOT NULL,
    created_at DATETIME
);

CREATE TABLE gold_standard (
    url VARCHAR(255) PRIMARY KEY,
    gold_text LONGTEXT NOT NULL,
    created_at DATETIME,
    FOREIGN KEY (url) REFERENCES web_resources(url)
    ON DELETE CASCADE
);

CREATE TABLE parsed_documents (
    url VARCHAR(255) PRIMARY KEY,
    domain VARCHAR(255) NOT NULL,
    parsed_text LONGTEXT NOT NULL,
    created_at DATETIME,

    FOREIGN KEY (url) REFERENCES web_resources(url)
    ON DELETE CASCADE
);
CREATE TABLE evaluations (
    url VARCHAR(255) PRIMARY KEY NOT NULL,
    domain VARCHAR(255) NOT NULL,
    f1 FLOAT,
    precision_score FLOAT,
    recall_score FLOAT,
    created_at DATETIME,
    FOREIGN KEY (url) REFERENCES web_resources(url)
    ON DELETE CASCADE
);

CREATE TABLE judge_evaluations (
    url VARCHAR(255) NOT NULL PRIMARY KEY,
    domain VARCHAR(255) NOT NULL,
    judge_score FLOAT NOT NULL,
    created_at DATETIME,
    FOREIGN KEY (url) REFERENCES web_resources(url)
    ON DELETE CASCADE
);