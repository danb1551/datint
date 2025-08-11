from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
import sqlite3
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'c6ea2833b6431041f67550e29786041d'
UPLOAD_FOLDER = 'fotky'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
USERNAME_ADMIN = "admin"
PASSWORD_ADMIN = "admin"

def init_db():
    with sqlite3.connect('users.db') as conn:
        cursor = conn.cursor()
        cursor.execute('''CREATE TABLE IF NOT EXISTS users (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            username TEXT UNIQUE NOT NULL,
                            password TEXT NOT NULL,
                            name TEXT,
                            instagram TEXT,
                            status TEXT,
                            room TEXT,
                            gender TEXT,
                            age INTEGER,
                            info TEXT,
                            photo TEXT
                          )''')
        conn.commit()

@app.route('/fotky/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/')
def index():
    if 'username' in session:
        with sqlite3.connect('users.db') as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT name, instagram, status, room, gender, age, info, photo FROM users')
            users = cursor.fetchall()
        return render_template('index.html', logged_in=True, users=users)
    else:
        return render_template('index.html', logged_in=False)

@app.route('/register', methods=['GET', 'POST'])
def register():
    error_message = None
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        name = request.form['name']
        instagram = request.form['instagram']
        status = request.form['status']
        room = request.form['room']
        gender = request.form['gender']
        age = request.form['age']
        info = request.form['info']
        photo = request.files['photo']

        if photo:
            filename = secure_filename(f"{username}.{photo.filename.rsplit('.', 1)[1].lower()}")
            photo.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        else:
            filename = None

        if instagram and instagram[0] == "@":
            instagram = instagram[1:]

        with sqlite3.connect('users.db') as conn:
            cursor = conn.cursor()
            try:
                cursor.execute('INSERT INTO users (username, password, name, instagram, status, room, gender, age, info, photo) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                               (username, password, name, instagram, status, room, gender, age, info, filename))
                conn.commit()
                return redirect(url_for('login'))
            except sqlite3.IntegrityError:
                error_message = 'Uživatel s tímto uživatelským jménem již existuje.'

    return render_template('register.html', error_message=error_message)


@app.route('/login', methods=['GET', 'POST'])
def login():
    error_message = None
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        with sqlite3.connect('users.db') as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM users WHERE username = ? AND password = ?', (username, password))
            user = cursor.fetchone()

            if user:
                session['username'] = username
                return redirect(url_for('index'))
            else:
                error_message = 'Nesprávné uživatelské jméno nebo heslo.'

    return render_template('login.html', error_message=error_message)


@app.route('/logout')
def logout():
    session.pop('username', None)
    flash('Byli jste odhlášeni.', 'success')
    return redirect(url_for('index'))

@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'username' not in session:
        flash('Pro přístup k profilu se musíte přihlásit.', 'danger')
        return redirect(url_for('login'))

    username = session['username']
    if request.method == 'POST':
        name = request.form['name']
        instagram = request.form['instagram']
        status = request.form['status']
        room = request.form['room']
        gender = request.form['gender']
        age = request.form['age']
        info = request.form['info']
        photo = request.files['photo']

        # Získání aktuální fotky uživatele
        with sqlite3.connect('users.db') as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT photo FROM users WHERE username = ?', (username,))
            current_photo_row = cursor.fetchone()
            current_photo = current_photo_row[0] if current_photo_row else None

        if photo and photo.filename:
            filename = secure_filename(f"{username}.{photo.filename.rsplit('.', 1)[1].lower()}")
            photo.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        else:
            filename = current_photo  # Zachováme stávající fotku, pokud není nahrána nová.

        with sqlite3.connect('users.db') as conn:
            cursor = conn.cursor()
            cursor.execute('UPDATE users SET name = ?, instagram = ?, status = ?, room = ?, gender = ?, age = ?, info = ?, photo = ? WHERE username = ?',
                           (name, instagram, status, room, gender, age, info, filename, username))
            conn.commit()
            flash('Profil byl úspěšně aktualizován.', 'success')
            return redirect(url_for('profile'))  # Přesměrování na stránku profilu

    with sqlite3.connect('users.db') as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT name, instagram, status, room, gender, age, info, photo FROM users WHERE username = ?', (username,))
        user = cursor.fetchone()

    return render_template('profile.html', user=user)

@app.route('/admin', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if username == USERNAME_ADMIN and password == PASSWORD_ADMIN:
            session['admin_logged_in'] = True
            flash('Přihlášení bylo úspěšné.', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Nesprávné přihlašovací údaje.', 'danger')

    return render_template('admin_login.html')

@app.route('/admin/dashboard')
def admin_dashboard():
    if not session.get('admin_logged_in'):
        flash('Pro přístup k této stránce se musíte přihlásit.', 'danger')
        return redirect(url_for('admin_login'))

    with sqlite3.connect('users.db') as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users')
        users = cursor.fetchall()

    return render_template('admin_dashboard.html', users=users)

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    flash('Byli jste úspěšně odhlášeni.', 'success')
    return redirect(url_for('admin_login'))

@app.route('/admin/edit/<int:user_id>', methods=['GET', 'POST'])
def admin_edit_user(user_id):
    if not session.get('admin_logged_in'):
        flash('Pro přístup k této stránce se musíte přihlásit.', 'danger')
        return redirect(url_for('admin_login'))

    with sqlite3.connect('users.db') as conn:
        cursor = conn.cursor()

        # Načíst uživatele podle ID
        cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))
        user = cursor.fetchone()

        if not user:
            flash('Uživatel nenalezen.', 'danger')
            return redirect(url_for('admin_dashboard'))

        if request.method == 'POST':
            name = request.form['name']
            instagram = request.form['instagram']
            status = request.form['status']  # Uložení zvoleného statusu
            room = request.form['room']
            gender = request.form['gender']
            age = request.form['age']
            info = request.form['info']
            photo = request.files['photo']

            # Zpracování nové profilové fotky
            current_photo = user[10]
            if photo and photo.filename:
                filename = secure_filename(f"{user[1]}.{photo.filename.rsplit('.', 1)[1].lower()}")
                photo.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            else:
                filename = current_photo

            # Aktualizace uživatele v databázi
            cursor.execute('''UPDATE users
                              SET name = ?, instagram = ?, status = ?, room = ?, gender = ?, age = ?, info = ?, photo = ?
                              WHERE id = ?''',
                           (name, instagram, status, room, gender, age, info, filename, user_id))
            conn.commit()
            flash('Účet byl úspěšně aktualizován.', 'success')
            return redirect(url_for('admin_dashboard'))

    return render_template('admin_edit_user.html', user=user)

@app.route('/admin/delete/<int:user_id>', methods=['POST'])
def admin_delete_user(user_id):
    if not session.get('admin_logged_in'):
        flash('Pro přístup k této stránce se musíte přihlásit.', 'danger')
        return redirect(url_for('admin_login'))

    with sqlite3.connect('users.db') as conn:
        cursor = conn.cursor()
        # Získání jména souboru s fotkou před smazáním uživatele
        cursor.execute('SELECT photo FROM users WHERE id = ?', (user_id,))
        photo = cursor.fetchone()

        if photo and photo[0]:  # Pokud má uživatel profilovou fotku, smažeme ji
            photo_path = os.path.join(app.config['UPLOAD_FOLDER'], photo[0])
            if os.path.exists(photo_path):
                os.remove(photo_path)

        # Smazání uživatele z databáze
        cursor.execute('DELETE FROM users WHERE id = ?', (user_id,))
        conn.commit()

    flash('Uživatel byl úspěšně smazán.', 'success')
    return redirect(url_for('admin_dashboard'))



if __name__ == '__main__':
    init_db()
    app.run(debug=True)