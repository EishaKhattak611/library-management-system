# LibraCore – Book Management Module
## Week 2 – Library Management System

### Project Structure
```
library_app/
├── app.py                  # Flask application + routes + models
├── requirements.txt
├── static/
│   ├── css/style.css       # All styling
│   └── js/main.js          # Modal + auto-dismiss flash
└── templates/
    ├── base.html           # Sidebar layout + modal
    ├── books_list.html     # View all + search + pagination
    ├── add_book.html       # Add book form
    ├── edit_book.html      # Edit book form
    └── view_book.html      # Single book detail
```

### Setup Instructions

#### 1. Install dependencies
```bash
pip install -r requirements.txt
```

#### 2. Configure Database
Open `app.py` and update the database URI:

**For MySQL (recommended for submission):**
```python
app.config['SQLALCHEMY_DATABASE_URI'] = (
    'mysql+pymysql://your_username:your_password@localhost/library_db'
)
```

**For SQLite (quick local testing):**
```python
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///library.db'
```

#### 3. Create MySQL database (if using MySQL)
```sql
CREATE DATABASE library_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```
SQLAlchemy will create the `books` table automatically on first run.

#### 4. Run the application
```bash
python app1.py
```
Visit: http://127.0.0.1:5000

---

### Features Implemented

| Feature | Status |
|---------|--------|
| Add new book (with validation) | ✅ |
| Edit/update book | ✅ |
| Delete book (with confirmation modal) | ✅ |
| View all books (paginated table) | ✅ |
| Search by title / author / category / ISBN | ✅ |
| Sort by title / author / category / year | ✅ |
| Client-side validation | ✅ |
| Server-side validation | ✅ |
| Flash notifications | ✅ |
| Availability tracking | ✅ |

### Database Schema
```sql
CREATE TABLE books (
    book_id   INT AUTO_INCREMENT PRIMARY KEY,
    title     VARCHAR(255) NOT NULL,
    author    VARCHAR(255) NOT NULL,
    category  VARCHAR(100) NOT NULL,
    isbn      VARCHAR(20)  NOT NULL UNIQUE,
    publisher VARCHAR(255),
    year      INT,
    quantity  INT          NOT NULL DEFAULT 1,
    available INT          NOT NULL DEFAULT 1
);
```
