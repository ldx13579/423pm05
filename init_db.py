from app import create_app
from extensions import db
from models import User, SubjectCategory, Competition, AwardSetting
from datetime import datetime, timedelta

def init_database():
    app = create_app('development')
    
    with app.app_context():
        db.create_all()
        print("数据库表已创建")
        
        if User.query.filter_by(username='admin').first():
            print("数据库已初始化，跳过")
            return
        
        admin = User(
            username='admin',
            email='admin@competition.com',
            real_name='系统管理员',
            phone='13800000000',
            organization='竞赛组委会',
            role='admin'
        )
        admin.set_password('admin123')
        db.session.add(admin)
        
        judge1 = User(
            username='judge1',
            email='judge1@competition.com',
            real_name='张评委',
            phone='13800000001',
            organization='某大学计算机学院',
            role='judge'
        )
        judge1.set_password('judge123')
        db.session.add(judge1)
        
        judge2 = User(
            username='judge2',
            email='judge2@competition.com',
            real_name='李评委',
            phone='13800000002',
            organization='某科技公司',
            role='judge'
        )
        judge2.set_password('judge123')
        db.session.add(judge2)
        
        student1 = User(
            username='student1',
            email='student1@example.com',
            real_name='张三',
            phone='13900000001',
            organization='北京大学',
            role='student'
        )
        student1.set_password('student123')
        db.session.add(student1)
        
        student2 = User(
            username='student2',
            email='student2@example.com',
            real_name='李四',
            phone='13900000002',
            organization='清华大学',
            role='student'
        )
        student2.set_password('student123')
        db.session.add(student2)
        
        student3 = User(
            username='student3',
            email='student3@example.com',
            real_name='王五',
            phone='13900000003',
            organization='浙江大学',
            role='student'
        )
        student3.set_password('student123')
        db.session.add(student3)
        
        cat1 = SubjectCategory(
            name='计算机科学',
            code='CS',
            description='计算机科学与技术相关竞赛'
        )
        db.session.add(cat1)
        
        cat2 = SubjectCategory(
            name='数学',
            code='MATH',
            description='数学相关竞赛'
        )
        db.session.add(cat2)
        
        cat3 = SubjectCategory(
            name='电子信息',
            code='EE',
            description='电子信息工程相关竞赛'
        )
        db.session.add(cat3)
        
        sub_cat1_1 = SubjectCategory(
            name='人工智能',
            code='CS-AI',
            description='人工智能、机器学习相关竞赛',
            parent_id=1
        )
        db.session.add(sub_cat1_1)
        
        sub_cat1_2 = SubjectCategory(
            name='程序设计',
            code='CS-PROG',
            description='程序设计、算法竞赛',
            parent_id=1
        )
        db.session.add(sub_cat1_2)
        
        db.session.commit()
        print("分类数据已添加")
        
        now = datetime.now()
        
        comp1 = Competition(
            title='2024年全国大学生程序设计竞赛',
            description='面向全国大学生的程序设计竞赛，考察算法设计与编程能力。',
            subject_category_id=6,
            registration_start=now - timedelta(days=10),
            registration_end=now + timedelta(days=20),
            submission_start=now + timedelta(days=25),
            submission_end=now + timedelta(days=55),
            status='registration_open',
            allow_team=True,
            max_team_size=3,
            max_submissions=3,
            submission_requirements='请提交完整的源代码和说明文档。',
            allowed_file_types='pdf,doc,docx,zip,py,java,cpp',
            created_by=1
        )
        db.session.add(comp1)
        
        comp2 = Competition(
            title='人工智能创新大赛',
            description='聚焦人工智能技术创新，鼓励学生在AI领域的探索与应用。',
            subject_category_id=5,
            registration_start=now - timedelta(days=30),
            registration_end=now - timedelta(days=5),
            submission_start=now,
            submission_end=now + timedelta(days=30),
            status='submission_open',
            allow_team=True,
            max_team_size=4,
            max_submissions=2,
            submission_requirements='请提交项目报告、演示视频和源代码。',
            allowed_file_types='pdf,doc,docx,zip,mp4,py,ipynb',
            created_by=1
        )
        db.session.add(comp2)
        
        comp3 = Competition(
            title='数学建模挑战赛',
            description='运用数学建模方法解决实际问题的竞赛。',
            subject_category_id=2,
            registration_start=now - timedelta(days=60),
            registration_end=now - timedelta(days=40),
            submission_start=now - timedelta(days=35),
            submission_end=now - timedelta(days=15),
            status='completed',
            allow_team=True,
            max_team_size=3,
            max_submissions=1,
            submission_requirements='提交建模论文和代码。',
            allowed_file_types='pdf,doc,docx,zip',
            created_by=1
        )
        db.session.add(comp3)
        
        db.session.commit()
        print("竞赛数据已添加")
        
        comp1_award1 = AwardSetting(
            competition_id=1,
            award_level='special',
            award_name='特等奖',
            count=1,
            min_score=95,
            sort_order=1
        )
        db.session.add(comp1_award1)
        
        comp1_award2 = AwardSetting(
            competition_id=1,
            award_level='gold',
            award_name='一等奖',
            count=5,
            min_score=85,
            sort_order=2
        )
        db.session.add(comp1_award2)
        
        comp1_award3 = AwardSetting(
            competition_id=1,
            award_level='silver',
            award_name='二等奖',
            count=10,
            min_score=75,
            sort_order=3
        )
        db.session.add(comp1_award3)
        
        comp1_award4 = AwardSetting(
            competition_id=1,
            award_level='bronze',
            award_name='三等奖',
            count=20,
            min_score=60,
            sort_order=4
        )
        db.session.add(comp1_award4)
        
        comp2_award1 = AwardSetting(
            competition_id=2,
            award_level='gold',
            award_name='最佳创新奖',
            count=3,
            min_score=90,
            sort_order=1
        )
        db.session.add(comp2_award1)
        
        comp2_award2 = AwardSetting(
            competition_id=2,
            award_level='silver',
            award_name='优秀项目奖',
            count=10,
            min_score=75,
            sort_order=2
        )
        db.session.add(comp2_award2)
        
        comp3_award1 = AwardSetting(
            competition_id=3,
            award_level='special',
            award_name='特等奖',
            count=2,
            min_score=95,
            sort_order=1
        )
        db.session.add(comp3_award1)
        
        comp3_award2 = AwardSetting(
            competition_id=3,
            award_level='gold',
            award_name='一等奖',
            count=8,
            min_score=85,
            sort_order=2
        )
        db.session.add(comp3_award2)
        
        db.session.commit()
        print("奖项设置已添加")
        
        print("\n" + "="*50)
        print("数据库初始化完成！")
        print("="*50)
        print("\n测试账号:")
        print("  管理员: admin / admin123")
        print("  评委1: judge1 / judge123")
        print("  评委2: judge2 / judge123")
        print("  学生1: student1 / student123")
        print("  学生2: student2 / student123")
        print("  学生3: student3 / student123")
        print("\n示例竞赛:")
        print("  1. 2024年全国大学生程序设计竞赛 (报名中)")
        print("  2. 人工智能创新大赛 (提交中)")
        print("  3. 数学建模挑战赛 (已完成)")

if __name__ == '__main__':
    init_database()
