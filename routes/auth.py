from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_user, logout_user, login_required, current_user
from urllib.parse import urlparse
from extensions import db
from models import User

auth = Blueprint('auth', __name__)

@auth.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        remember = request.form.get('remember') == 'on'
        
        user = User.query.filter_by(username=username).first()
        
        if user is None or not user.check_password(password):
            flash('用户名或密码错误', 'danger')
            return redirect(url_for('auth.login'))
        
        if not user.is_active:
            flash('账户已被禁用，请联系管理员', 'danger')
            return redirect(url_for('auth.login'))
        
        login_user(user, remember=remember)
        
        next_page = request.args.get('next')
        if not next_page or urlparse(next_page).netloc != '':
            next_page = url_for('main.dashboard')
        
        return redirect(next_page)
    
    return render_template('auth/login.html')

@auth.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        password2 = request.form.get('password2')
        real_name = request.form.get('real_name')
        phone = request.form.get('phone')
        
        if password != password2:
            flash('两次输入的密码不一致', 'danger')
            return redirect(url_for('auth.register'))
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'danger')
            return redirect(url_for('auth.register'))
        
        if User.query.filter_by(email=email).first():
            flash('邮箱已被注册', 'danger')
            return redirect(url_for('auth.register'))
        
        if phone and User.query.filter_by(phone=phone).first():
            flash('该手机号已被注册', 'danger')
            return redirect(url_for('auth.register'))
        
        user = User(
            username=username,
            email=email,
            real_name=real_name,
            phone=phone,
            role='student'
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        flash('注册成功！请登录', 'success')
        return redirect(url_for('auth.login'))
    
    return render_template('auth/register.html')

@auth.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('main.index'))

@auth.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        new_email = request.form.get('email')
        new_phone = request.form.get('phone')
        
        if new_email and new_email != current_user.email:
            if User.query.filter_by(email=new_email).first():
                flash('该邮箱已被其他用户占用', 'danger')
                return redirect(url_for('auth.profile'))
            current_user.email = new_email
        
        if new_phone and new_phone != current_user.phone:
            if User.query.filter_by(phone=new_phone).first():
                flash('该手机号已被其他用户占用', 'danger')
                return redirect(url_for('auth.profile'))
            current_user.phone = new_phone
        
        current_user.real_name = request.form.get('real_name', current_user.real_name)
        current_user.organization = request.form.get('organization', current_user.organization)
        
        new_password = request.form.get('new_password')
        if new_password:
            new_password = new_password.strip()
            if not new_password:
                flash('新密码不能为空', 'danger')
                return redirect(url_for('auth.profile'))
            
            if len(new_password) < 6:
                flash('密码长度至少6位', 'danger')
                return redirect(url_for('auth.profile'))
            
            current_password = request.form.get('current_password')
            if not current_user.check_password(current_password):
                flash('当前密码错误', 'danger')
                return redirect(url_for('auth.profile'))
            
            current_user.set_password(new_password)
            flash('密码修改成功', 'success')
        
        db.session.commit()
        flash('个人信息更新成功', 'success')
        return redirect(url_for('auth.profile'))
    
    return render_template('auth/profile.html')
