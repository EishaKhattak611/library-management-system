-- ═══════════════════════════════════════════════════════════════
-- Library Management System: database setup
-- Creates library_db with its four tables and some sample data.
-- Run once:  mysql -u root -p < setup_db.sql
-- ═══════════════════════════════════════════════════════════════

CREATE DATABASE IF NOT EXISTS library_db;
USE library_db;

-- 1. Titles: one row per unique book title
CREATE TABLE IF NOT EXISTS titles (
    title_id  INT          NOT NULL AUTO_INCREMENT,
    title     VARCHAR(200) NOT NULL,
    author    VARCHAR(150) NOT NULL,
    category  VARCHAR(100) NOT NULL,
    isbn      VARCHAR(20)  NOT NULL UNIQUE,
    publisher VARCHAR(150),
    year      INT,
    PRIMARY KEY (title_id)
);

-- 2. Book copies: one row per physical copy
CREATE TABLE IF NOT EXISTS book_copies (
    copy_id  INT         NOT NULL AUTO_INCREMENT,
    title_id INT         NOT NULL,
    status   VARCHAR(20) NOT NULL DEFAULT 'available',
    PRIMARY KEY (copy_id),
    FOREIGN KEY (title_id) REFERENCES titles(title_id) ON DELETE CASCADE
);

-- 3. Members
CREATE TABLE IF NOT EXISTS members (
    member_id INT          NOT NULL AUTO_INCREMENT,
    name      VARCHAR(150) NOT NULL,
    email     VARCHAR(150) NOT NULL UNIQUE,
    phone     VARCHAR(20),
    address   VARCHAR(300),
    PRIMARY KEY (member_id)
);

-- 4. Issues: links a member to a specific copy
CREATE TABLE IF NOT EXISTS issues (
    issue_id    INT         NOT NULL AUTO_INCREMENT,
    member_id   INT         NOT NULL,
    copy_id     INT         NOT NULL,
    issue_date  DATE        NOT NULL,
    due_date    DATE        NOT NULL,
    return_date DATE,
    status      VARCHAR(20) NOT NULL DEFAULT 'issued',
    fine_amount INT         NOT NULL DEFAULT 0,
    fine_paid   TINYINT     NOT NULL DEFAULT 0,
    PRIMARY KEY (issue_id),
    FOREIGN KEY (member_id) REFERENCES members(member_id),
    FOREIGN KEY (copy_id)   REFERENCES book_copies(copy_id)
);

-- ── Sample data ──────────────────────────────────────────────────

INSERT INTO titles (title, author, category, isbn, publisher, year) VALUES
('Introduction to Algorithms', 'Thomas H. Cormen',    'Computer Science',     '978-0-262-03384-8', 'MIT Press',      2022),
('Clean Code',                 'Robert C. Martin',    'Software Engineering', '978-0-13-235088-4', 'Prentice Hall',  2008),
('The Great Gatsby',           'F. Scott Fitzgerald', 'Fiction',              '978-0-7432-7356-5', 'Scribner',       2004),
('A Brief History of Time',    'Stephen Hawking',     'Science',              '978-0-553-38016-3', 'Bantam Books',   1998),
('Design Patterns',            'Gang of Four',        'Software Engineering', '978-0-20-163361-5', 'Addison-Wesley', 1994);

-- 3 copies of Introduction to Algorithms (copy_id 1-3)
INSERT INTO book_copies (title_id, status) VALUES (1,'available'),(1,'available'),(1,'available');
-- 2 copies of Clean Code (copy_id 4-5)
INSERT INTO book_copies (title_id, status) VALUES (2,'available'),(2,'available');
-- 2 copies of The Great Gatsby (copy_id 6-7)
INSERT INTO book_copies (title_id, status) VALUES (3,'available'),(3,'available');
-- 1 copy of A Brief History of Time (copy_id 8)
INSERT INTO book_copies (title_id, status) VALUES (4,'available');
-- 3 copies of Design Patterns (copy_id 9-11)
INSERT INTO book_copies (title_id, status) VALUES (5,'available'),(5,'available'),(5,'available');

INSERT INTO members (name, email, phone, address) VALUES
('Hina Shah',  'hina@example.com', '0300-1234567', 'University Town, Peshawar'),
('Ali Hassan', 'ali@example.com',  '0321-9876543', 'Hayatabad, Peshawar'),
('Sara Khan',  'sara@example.com', '0333-5556789', 'University Road, Peshawar');
