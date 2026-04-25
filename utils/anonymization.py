import re
from models import Registration, Submission

SENSITIVE_PATTERNS = [
    (r'\b(?:作者|姓名|名字|学生名|团队名|团队名称|队长|队员|成员)[:：\s]*[^\n\r]{2,20}', '作者信息已隐藏'),
    (r'\b(?:学校|大学|学院|中学|小学|单位)[:：\s]*[^\n\r]{2,30}', '学校信息已隐藏'),
    (r'\b(?:院系|系别|专业|班级)[:：\s]*[^\n\r]{2,20}', '院系信息已隐藏'),
    (r'\b(?:指导老师|指导教师|导师|指导)[:：\s]*[^\n\r]{2,20}', '指导老师信息已隐藏'),
    (r'\b(?:邮箱|email|e-mail)[:：\s]*[^\n\r]{5,40}', '联系邮箱已隐藏'),
    (r'\b(?:电话|手机|联系方式|联系电话)[:：\s]*[\d\-\s]{7,15}', '联系电话已隐藏'),
    (r'1[3-9]\d{9}', '****'),
    (r'[\w\.-]+@[\w\.-]+\.\w+', '****@****.***'),
]

def anonymize_text(text, registration=None):
    if text is None:
        return None
    
    text = str(text)
    
    for pattern, replacement in SENSITIVE_PATTERNS:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    
    if registration:
        if registration.user and registration.user.real_name:
            text = text.replace(registration.user.real_name, '参赛者')
        
        if registration.team_name:
            text = text.replace(registration.team_name, '参赛团队')
        
        if registration.school:
            text = text.replace(registration.school, '参赛学校')
        
        if registration.department:
            text = text.replace(registration.department, '参赛院系')
        
        if registration.mentor_name:
            text = text.replace(registration.mentor_name, '指导老师')
        
        if registration.user and registration.user.username:
            text = text.replace(registration.user.username, '参赛者')
    
    return text

def generate_anonymous_id(competition_id, registration_id):
    return f"A{competition_id:04d}-{registration_id:05d}"

def get_anonymized_submission_info(submission):
    registration = submission.registration
    competition = submission.competition
    
    if not competition.enable_anonymization:
        return {
            'submission': submission,
            'registration': registration,
            'display_name': registration.team_name or registration.user.real_name or '参赛者',
            'display_title': submission.title,
            'display_description': submission.description,
            'is_anonymized': False
        }
    
    anonymous_id = generate_anonymous_id(competition.id, registration.id)
    
    display_title = anonymize_text(submission.title, registration)
    display_description = anonymize_text(submission.description, registration)
    
    return {
        'submission': submission,
        'registration': registration,
        'display_name': f'匿名作品 #{anonymous_id}',
        'display_title': display_title,
        'display_description': display_description,
        'is_anonymized': True,
        'anonymous_id': anonymous_id
    }
