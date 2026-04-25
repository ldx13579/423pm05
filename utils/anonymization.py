import re
import os
from io import BytesIO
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


def sanitize_file_metadata(file_path, file_ext):
    """
    清除文件元数据中的敏感信息
    支持: PDF, DOCX, 图片 (JPG, PNG等)
    """
    file_ext = file_ext.lower()
    
    if file_ext == '.pdf':
        return _sanitize_pdf_metadata(file_path)
    elif file_ext == '.docx':
        return _sanitize_docx_metadata(file_path)
    elif file_ext in ['.jpg', '.jpeg', '.png', '.gif', '.tiff', '.bmp']:
        return _sanitize_image_metadata(file_path)
    else:
        return False, '不支持的文件类型'


def _sanitize_pdf_metadata(file_path):
    """清除PDF文件元数据"""
    try:
        from PyPDF2 import PdfReader, PdfWriter
        
        reader = PdfReader(file_path)
        writer = PdfWriter()
        
        for page in reader.pages:
            writer.add_page(page)
        
        writer.add_metadata({
            '/Title': '作品',
            '/Author': '匿名',
            '/Subject': '',
            '/Creator': '',
            '/Producer': '',
            '/CreationDate': '',
            '/ModDate': '',
        })
        
        with open(file_path, 'wb') as output_file:
            writer.write(output_file)
        
        return True, 'PDF元数据已清除'
    except ImportError:
        return False, 'PyPDF2库未安装'
    except Exception as e:
        return False, f'处理PDF失败: {str(e)}'


def _sanitize_docx_metadata(file_path):
    """清除Word文档元数据"""
    try:
        from docx import Document
        
        doc = Document(file_path)
        
        core_props = doc.core_properties
        core_props.title = '作品'
        core_props.author = '匿名'
        core_props.subject = ''
        core_props.keywords = ''
        core_props.comments = ''
        core_props.category = ''
        core_props.content_status = ''
        core_props.language = ''
        core_props.version = ''
        
        doc.save(file_path)
        return True, 'Word文档元数据已清除'
    except ImportError:
        return False, 'python-docx库未安装'
    except Exception as e:
        return False, f'处理Word文档失败: {str(e)}'


def _sanitize_image_metadata(file_path):
    """清除图片EXIF元数据"""
    try:
        from PIL import Image
        
        img = Image.open(file_path)
        
        data = list(img.getdata())
        img_without_exif = Image.new(img.mode, img.size)
        img_without_exif.putdata(data)
        
        img_without_exif.save(file_path, quality=95 if img.format in ['JPEG', 'JPG'] else 'keep')
        
        return True, '图片EXIF元数据已清除'
    except ImportError:
        return False, 'Pillow库未安装'
    except Exception as e:
        return False, f'处理图片失败: {str(e)}'


def sanitize_uploaded_file(file_path, original_filename):
    """
    检查文件扩展名并清除元数据
    """
    _, ext = os.path.splitext(original_filename)
    ext = ext.lower()
    
    supported_extensions = ['.pdf', '.docx', '.jpg', '.jpeg', '.png', '.gif', '.tiff', '.bmp']
    
    if ext in supported_extensions:
        success, message = sanitize_file_metadata(file_path, ext)
        return success, message
    else:
        return False, f'不支持清除元数据的文件类型: {ext}'
