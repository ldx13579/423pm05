from flask import Flask, render_template, redirect, url_for, flash, request
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, current_user
from config import config
from datetime import datetime
import os
import re

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = '请先登录后再访问此页面'

def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)
    
    db.init_app(app)
    login_manager.init_app(app)
    
    from routes.auth import auth as auth_blueprint
    app.register_blueprint(auth_blueprint, url_prefix='/auth')
    
    from routes.admin import admin as admin_blueprint
    app.register_blueprint(admin_blueprint, url_prefix='/admin')
    
    from routes.competition import competition as competition_blueprint
    app.register_blueprint(competition_blueprint, url_prefix='/competition')
    
    from routes.student import student as student_blueprint
    app.register_blueprint(student_blueprint, url_prefix='/student')
    
    from routes.judge import judge as judge_blueprint
    app.register_blueprint(judge_blueprint, url_prefix='/judge')
    
    from routes.mentor import mentor as mentor_blueprint
    app.register_blueprint(mentor_blueprint, url_prefix='/mentor')
    
    from routes.main import main as main_blueprint
    app.register_blueprint(main_blueprint)
    
    @app.context_processor
    def inject_now():
        return {'now': datetime.utcnow()}
    
    @app.template_filter('nl2br')
    def nl2br_filter(s):
        if s is None:
            return ''
        s = str(s)
        s = s.replace('\r\n', '\n').replace('\r', '\n')
        s = s.replace('\n', '<br>\n')
        return s
    
    @app.errorhandler(404)
    def page_not_found(e):
        return render_template('errors/404.html'), 404
    
    @app.errorhandler(500)
    def internal_server_error(e):
        return render_template('errors/500.html'), 500
    
    with app.app_context():
        db.create_all()
    
    return app

if __name__ == '__main__':
    app = create_app('development')
    app.run(debug=True, host='0.0.0.0', port=5000)
