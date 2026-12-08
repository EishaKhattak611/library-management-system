from datetime import date, timedelta, datetime
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import or_

app = Flask(__name__)
app.secret_key = 'library_secret_key_2024'

app.config['SQLALCHEMY_DATABASE_URI'] = (
    'mysql+pymysql://root:your_password@localhost/library_db'
)
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

FINE_PER_DAY = 10


# ══════════════════════════════════════════════════════════════════
# MODELS
# ══════════════════════════════════════════════════════════════════

class Title(db.Model):
    """
    Stores metadata about a book — one row per unique title.
    e.g. 'Clean Code' by Robert Martin has ONE row here.
    """
    __tablename__ = 'titles'

    title_id  = db.Column(db.Integer, primary_key=True, autoincrement=True)
    title     = db.Column(db.String(200), nullable=False)
    author    = db.Column(db.String(150), nullable=False)
    category  = db.Column(db.String(100), nullable=False)
    isbn      = db.Column(db.String(20),  unique=True, nullable=False)
    publisher = db.Column(db.String(150))
    year      = db.Column(db.Integer)

    # One title can have many physical copies
    copies = db.relationship('BookCopy', backref='title_info', lazy=True,
                             cascade='all, delete-orphan')

    @property
    def total_copies(self):
        return len(self.copies)

    @property
    def available_copies(self):
        return sum(1 for c in self.copies if c.status == 'available')


class BookCopy(db.Model):
    """
    Each physical copy of a book — one row per copy.
    e.g. 3 copies of 'Clean Code' = 3 rows here, each with unique copy_id.
    """
    __tablename__ = 'book_copies'

    copy_id  = db.Column(db.Integer, primary_key=True, autoincrement=True)
    title_id = db.Column(db.Integer, db.ForeignKey('titles.title_id'), nullable=False)
    status   = db.Column(db.String(20), nullable=False, default='available')
    # status can be: 'available', 'issued', 'lost', 'damaged'


class Member(db.Model):
    __tablename__ = 'members'

    member_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name      = db.Column(db.String(150), nullable=False)
    email     = db.Column(db.String(150), nullable=False, unique=True)
    phone     = db.Column(db.String(20))
    address   = db.Column(db.String(300))


class Issue(db.Model):
    """
    Records which member borrowed which specific copy and when.
    Now links to copy_id (a specific physical book) instead of just book_id.
    """
    __tablename__ = 'issues'

    issue_id    = db.Column(db.Integer, primary_key=True, autoincrement=True)
    member_id   = db.Column(db.Integer, db.ForeignKey('members.member_id'), nullable=False)
    copy_id     = db.Column(db.Integer, db.ForeignKey('book_copies.copy_id'), nullable=False)
    issue_date  = db.Column(db.Date,    nullable=False)
    due_date    = db.Column(db.Date,    nullable=False)
    return_date = db.Column(db.Date,    nullable=True)
    status      = db.Column(db.String(20), nullable=False, default='issued')
    fine_amount = db.Column(db.Integer, nullable=False, default=0)
    fine_paid   = db.Column(db.Boolean, nullable=False, default=False)

    member = db.relationship('Member',   backref='issues')
    copy   = db.relationship('BookCopy', backref='issues')

    def calculate_fine(self):
        if self.status == 'returned' and self.return_date:
            if self.return_date > self.due_date:
                days = (self.return_date - self.due_date).days
                return days * FINE_PER_DAY
            return 0
        elif self.status != 'returned':
            today = date.today()
            if today > self.due_date:
                days = (today - self.due_date).days
                return days * FINE_PER_DAY
        return 0

    def is_overdue(self):
        return self.status == 'issued' and date.today() > self.due_date


# ══════════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════════

def validate_title_form(form, existing_isbn=None):
    errors = []
    title     = form.get('title', '').strip()
    author    = form.get('author', '').strip()
    category  = form.get('category', '').strip()
    isbn      = form.get('isbn', '').strip()
    publisher = form.get('publisher', '').strip()

    if not title:    errors.append('Title is required.')
    if not author:   errors.append('Author is required.')
    if not category: errors.append('Category is required.')
    if not isbn:     errors.append('ISBN is required.')

    if isbn and isbn != existing_isbn:
        if Title.query.filter_by(isbn=isbn).first():
            errors.append(f'A book with ISBN "{isbn}" already exists.')

    qty = form.get('quantity', '1')
    try:
        qty = int(qty)
        if qty < 1:
            errors.append('Number of copies must be at least 1.')
    except ValueError:
        qty = 1
        errors.append('Number of copies must be a whole number.')

    year_raw = form.get('year', '').strip()
    year = None
    if year_raw:
        try:
            year = int(year_raw)
            if year < 1000 or year > 2100:
                errors.append('Please enter a valid publication year.')
        except ValueError:
            errors.append('Year must be a number.')

    data = dict(title=title, author=author, category=category,
                isbn=isbn, publisher=publisher, year=year, quantity=qty)
    return data, errors


def validate_member_form(form, existing_email=None, existing_phone=None):
    errors = []
    name    = form.get('name', '').strip()
    email   = form.get('email', '').strip()
    phone   = form.get('phone', '').strip()
    address = form.get('address', '').strip()

    if not name:
        errors.append('Name is required.')
    if not email:
        errors.append('Email is required.')
    elif '@' not in email or '.' not in email:
        errors.append('Please enter a valid email address.')

    # Check for duplicate email
    if email and email != existing_email:
        if Member.query.filter_by(email=email).first():
            errors.append(f'A member with email "{email}" already exists.')

    # NEW: Check for duplicate phone number
    # We only check if a phone number was actually typed in
    if phone and phone != existing_phone:
        if Member.query.filter_by(phone=phone).first():
            errors.append(f'A member with phone number "{phone}" already exists.')

    data = dict(name=name, email=email, phone=phone, address=address)
    return data, errors


def member_has_overdue(member_id):
    today = date.today()
    overdue = Issue.query.filter_by(member_id=member_id, status='issued').filter(
        Issue.due_date < today
    ).first()
    return overdue is not None


# ══════════════════════════════════════════════════════════════════
# TITLE (BOOK CATALOGUE) ROUTES
# ══════════════════════════════════════════════════════════════════

@app.route('/')
@app.route('/books')
def book_list():
    sort_by  = request.args.get('sort', 'title')
    page     = request.args.get('page', 1, type=int)
    per_page = 10
    sort_col = Title.author if sort_by == 'author' else Title.title
    titles   = Title.query.order_by(sort_col).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return render_template('book_list_updated.html', books=titles, sort_by=sort_by)


@app.route('/books/add', methods=['GET', 'POST'])
def add_book():
    if request.method == 'POST':
        data, errors = validate_title_form(request.form)
        if errors:
            for e in errors:
                flash(e, 'error')
            return render_template('add_book.html', form_data=request.form)

        # Create the title record
        new_title = Title(
            title     = data['title'],
            author    = data['author'],
            category  = data['category'],
            isbn      = data['isbn'],
            publisher = data['publisher'],
            year      = data['year'],
        )
        db.session.add(new_title)
        db.session.flush()  # Get title_id before commit

        # Create one BookCopy row per physical copy
        for _ in range(data['quantity']):
            copy = BookCopy(title_id=new_title.title_id, status='available')
            db.session.add(copy)

        db.session.commit()
        flash(f'"{data["title"]}" added with {data["quantity"]} copy/copies.', 'success')
        return redirect(url_for('book_list'))

    return render_template('add_book.html', form_data={})


@app.route('/books/edit/<int:title_id>', methods=['GET', 'POST'])
def edit_book(title_id):
    book = Title.query.get_or_404(title_id)

    if request.method == 'POST':
        errors = []
        title     = request.form.get('title', '').strip()
        author    = request.form.get('author', '').strip()
        category  = request.form.get('category', '').strip()
        publisher = request.form.get('publisher', '').strip()

        if not title:    errors.append('Title is required.')
        if not author:   errors.append('Author is required.')
        if not category: errors.append('Category is required.')

        # How many copies to add
        add_copies = request.form.get('add_copies', '0')
        try:
            add_copies = int(add_copies)
            if add_copies < 0:
                errors.append('Cannot add a negative number of copies.')
        except ValueError:
            add_copies = 0
            errors.append('Number of copies must be a whole number.')

        year_raw = request.form.get('year', '').strip()
        year = None
        if year_raw:
            try:
                year = int(year_raw)
                if year < 1000 or year > 2100:
                    errors.append('Please enter a valid publication year.')
            except ValueError:
                errors.append('Year must be a number.')

        if errors:
            for e in errors:
                flash(e, 'error')
            return render_template('edit_book_updated.html', book=book)

        book.title     = title
        book.author    = author
        book.category  = category
        book.publisher = publisher
        book.year      = year

        # Add new copies if requested
        for _ in range(add_copies):
            copy = BookCopy(title_id=book.title_id, status='available')
            db.session.add(copy)

        db.session.commit()
        msg = f'"{book.title}" updated.'
        if add_copies > 0:
            msg += f' {add_copies} new copy/copies added.'
        flash(msg, 'success')
        return redirect(url_for('book_list'))

    return render_template('edit_book_updated.html', book=book)


@app.route('/books/delete/<int:title_id>', methods=['POST'])
def delete_book(title_id):
    book = Title.query.get_or_404(title_id)

    # Block deletion if any copies are currently issued
    issued_copies = [c for c in book.copies if c.status == 'issued']
    if issued_copies:
        flash(f'Cannot delete "{book.title}" — {len(issued_copies)} copy/copies are currently issued.', 'error')
        return redirect(url_for('book_list'))

    title_name = book.title
    db.session.delete(book)  # cascades to book_copies
    db.session.commit()
    flash(f'"{title_name}" and all its copies have been removed.', 'success')
    return redirect(url_for('book_list'))


@app.route('/books/search')
def search_books():
    query    = request.args.get('q', '').strip()
    field    = request.args.get('field', 'all')
    page     = request.args.get('page', 1, type=int)
    per_page = 10
    books    = None

    if query:
        like = f'%{query}%'
        if field == 'title':
            results = Title.query.filter(Title.title.ilike(like))
        elif field == 'author':
            results = Title.query.filter(Title.author.ilike(like))
        elif field == 'category':
            results = Title.query.filter(Title.category.ilike(like))
        elif field == 'isbn':
            results = Title.query.filter(Title.isbn.ilike(like))
        else:
            results = Title.query.filter(
                or_(Title.title.ilike(like), Title.author.ilike(like),
                    Title.category.ilike(like), Title.isbn.ilike(like))
            )
        books = results.order_by(Title.title).paginate(
            page=page, per_page=per_page, error_out=False
        )

    return render_template('search_books.html', books=books, query=query, field=field)


@app.route('/api/books/search')
def api_book_search():
    q = request.args.get('q', '').strip()

    # If they haven't typed anything, return an empty list
    if not q:
        return jsonify({'results': []})

    # Search for titles matching the text that ALSO have available copies
    results = Title.query.filter(
        Title.title.ilike(f'%{q}%'),
        Title.copies.any(BookCopy.status == 'available')
    ).limit(10).all()  # ONLY return top 10 matches to keep it lightning fast

    # Format the data exactly how the Select2 search bar expects it
    books_data = []
    for book in results:
        books_data.append({
            'id': book.title_id,
            'text': f"{book.title} (by {book.author}) — {book.available_copies} available"
        })

    return jsonify({'results': books_data})


@app.route('/api/members/search')
def api_member_search():
    q = request.args.get('q', '').strip()

    if not q:
        return jsonify({'results': []})

    # Search for members by Name, Email, or Phone!
    results = Member.query.filter(
        or_(
            Member.name.ilike(f'%{q}%'),
            Member.email.ilike(f'%{q}%'),
            Member.phone.ilike(f'%{q}%')
        )
    ).limit(10).all()

    members_data = []
    for member in results:
        members_data.append({
            'id': member.member_id,
            'text': f"{member.name} ({member.email}) - {member.phone or 'No phone'}"
        })

    return jsonify({'results': members_data})


@app.route('/books/<int:title_id>')
def book_detail(title_id):
    book = Title.query.get_or_404(title_id)
    return render_template('book_detail.html', book=book)


@app.route('/books/<int:title_id>/copies')
def book_copies(title_id):
    book   = Title.query.get_or_404(title_id)
    copies = BookCopy.query.filter_by(title_id=title_id).all()
    return render_template('book_copies.html', book=book, copies=copies)


@app.route('/copies/delete/<int:copy_id>', methods=['POST'])
def delete_copy(copy_id):
    copy = BookCopy.query.get_or_404(copy_id)
    if copy.status == 'issued':
        flash(f'Copy #{copy.copy_id} is currently issued and cannot be removed.', 'error')
        return redirect(url_for('book_copies', title_id=copy.title_id))
    title_id = copy.title_id
    db.session.delete(copy)
    db.session.commit()
    flash(f'Copy #{copy_id} has been removed.', 'success')
    return redirect(url_for('book_copies', title_id=title_id))


# ══════════════════════════════════════════════════════════════════
# MEMBER ROUTES
# ══════════════════════════════════════════════════════════════════

@app.route('/members')
def member_list():
    page     = request.args.get('page', 1, type=int)
    per_page = 10
    members  = Member.query.order_by(Member.name).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return render_template('member_list.html', members=members)


@app.route('/members/add', methods=['GET', 'POST'])
def add_member():
    if request.method == 'POST':
        data, errors = validate_member_form(request.form)
        if errors:
            for e in errors:
                flash(e, 'error')
            return render_template('add_member.html', form_data=request.form)

        member = Member(
            name    = data['name'],
            email   = data['email'],
            phone   = data['phone'],
            address = data['address'],
        )
        db.session.add(member)
        db.session.commit()
        flash(f'Member "{data["name"]}" has been added.', 'success')
        return redirect(url_for('member_list'))

    return render_template('add_member.html', form_data={})


@app.route('/members/edit/<int:member_id>', methods=['GET', 'POST'])
def edit_member(member_id):
    member = Member.query.get_or_404(member_id)

    if request.method == 'POST':
        data, errors = validate_member_form(
            request.form,
            existing_email=member.email,
            existing_phone=member.phone
        )
        if errors:
            for e in errors:
                flash(e, 'error')
            return render_template('edit_member.html', member=member)

        member.name    = data['name']
        member.email   = data['email']
        member.phone   = data['phone']
        member.address = data['address']

        db.session.commit()
        flash(f'"{member.name}" has been updated.', 'success')
        return redirect(url_for('member_list'))

    return render_template('edit_member.html', member=member)


@app.route('/members/delete/<int:member_id>', methods=['POST'])
def delete_member(member_id):
    member = Member.query.get_or_404(member_id)

    # Block deletion if member has currently issued books
    active = Issue.query.filter_by(member_id=member_id, status='issued').first()
    if active:
        flash(f'Cannot remove "{member.name}" — they have books currently issued.', 'error')
        return redirect(url_for('member_list'))

    name = member.name
    db.session.delete(member)
    db.session.commit()
    flash(f'"{name}" has been removed.', 'success')
    return redirect(url_for('member_list'))


@app.route('/members/<int:member_id>')
def member_detail(member_id):
    member = Member.query.get_or_404(member_id)
    return render_template('member_detail.html', member=member)


@app.route('/members/<int:member_id>/issues')
def member_issues(member_id):
    member = Member.query.get_or_404(member_id)
    issues = Issue.query.filter_by(member_id=member_id).order_by(Issue.issue_id.desc()).all()
    today  = date.today()
    return render_template('member_issues.html', member=member, issues=issues,
                           today=today, fine_per_day=FINE_PER_DAY)


# ══════════════════════════════════════════════════════════════════
# ISSUE ROUTES
# ══════════════════════════════════════════════════════════════════

@app.route('/issues')
def issue_list():
    page     = request.args.get('page', 1, type=int)
    per_page = 10
    issues   = Issue.query.order_by(Issue.issue_id.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    today = date.today()
    return render_template('issue_list_updated.html', issues=issues, today=today,
                           fine_per_day=FINE_PER_DAY)


@app.route('/issues/new', methods=['GET', 'POST'])
def issue_book():
    members = Member.query.order_by(Member.name).all()
    # Only show titles that have at least one available copy
    titles  = Title.query.filter(
        Title.copies.any(BookCopy.status == 'available')
    ).order_by(Title.title).all()

    if request.method == 'POST':
        member_id  = request.form.get('member_id', '').strip()
        title_id   = request.form.get('book_id',   '').strip()
        issue_date = request.form.get('issue_date', '').strip()
        due_date   = request.form.get('due_date',   '').strip()

        errors = []
        if not member_id:  errors.append('Please select a member.')
        if not title_id:   errors.append('Please select a book.')
        if not issue_date: errors.append('Issue date is required.')
        if not due_date:   errors.append('Due date is required.')

        issue_d, due_d = None, None
        if issue_date and due_date:
            issue_d = datetime.strptime(issue_date, '%Y-%m-%d').date()
            due_d   = datetime.strptime(due_date,   '%Y-%m-%d').date()
            if due_d < issue_d:
                errors.append('Due date cannot be earlier than the issue date.')

        if errors:
            for e in errors:
                flash(e, 'error')
            return render_template('issue_book.html', members=members, books=titles,
                                   form_data=request.form)

        # 1. Check title exists
        title = Title.query.get(title_id)
        if not title:
            flash('Selected book does not exist.', 'error')
            return render_template('issue_book.html', members=members, books=titles,
                                   form_data=request.form)

        # 2. Find an available copy
        available_copy = BookCopy.query.filter_by(
            title_id=int(title_id), status='available'
        ).first()
        if not available_copy:
            flash(f'"{title.title}" has no available copies right now.', 'error')
            return render_template('issue_book.html', members=members, books=titles,
                                   form_data=request.form)

        # 3. Check member exists
        member = Member.query.get(member_id)
        if not member:
            flash('Selected member does not exist.', 'error')
            return render_template('issue_book.html', members=members, books=titles,
                                   form_data=request.form)

        # 4. Block member if they have overdue books
        if member_has_overdue(member_id):
            flash(f'"{member.name}" has overdue books and cannot borrow until they are returned.', 'error')
            return render_template('issue_book.html', members=members, books=titles,
                                   form_data=request.form)

        # 5. Mark copy as issued
        available_copy.status = 'issued'

        # 6. Insert issue record linked to the specific copy
        issue = Issue(
            member_id  = int(member_id),
            copy_id    = available_copy.copy_id,
            issue_date = issue_d,
            due_date   = due_d,
            status     = 'issued',
            fine_amount= 0,
            fine_paid  = False
        )
        db.session.add(issue)
        db.session.commit()

        flash(
            f'"{title.title}" (Copy #{available_copy.copy_id}) issued to {member.name}.',
            'success'
        )
        return redirect(url_for('issue_list'))

    today = date.today()
    due   = today + timedelta(days=14)
    return render_template('issue_book.html', members=members, books=titles,
                           form_data={'issue_date': today, 'due_date': due})


@app.route('/issues/return/<int:issue_id>', methods=['POST'])
def return_book(issue_id):
    issue = Issue.query.get_or_404(issue_id)

    if issue.status == 'returned':
        flash('This book has already been returned.', 'error')
        return redirect(url_for('issue_list'))

    issue.return_date       = date.today()
    issue.fine_amount       = issue.calculate_fine()
    issue.copy.status       = 'available'  # Mark physical copy as available again

    if issue.fine_amount > 0:
        issue.status    = 'returned'
        issue.fine_paid = False
        db.session.commit()
        flash(f'"{issue.copy.title_info.title}" (Copy #{issue.copy_id}) returned. '
              f'Fine of Rs. {issue.fine_amount} is due.', 'error')
    else:
        issue.status    = 'returned'
        issue.fine_paid = True
        db.session.commit()
        flash(f'"{issue.copy.title_info.title}" (Copy #{issue.copy_id}) returned. No fine.', 'success')

    return redirect(url_for('issue_list'))


@app.route('/issues/pay_fine/<int:issue_id>', methods=['POST'])
def pay_fine(issue_id):
    issue = Issue.query.get_or_404(issue_id)
    issue.fine_paid = True
    db.session.commit()
    flash(f'Fine of Rs. {issue.fine_amount} has been marked as paid.', 'success')
    return redirect(url_for('issue_list'))


if __name__ == '__main__':
    app.run(debug=True)
