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