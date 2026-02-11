from flask import Flask, request, jsonify, render_template
from cv_scorer import CVScorer
import os
from dotenv import load_dotenv
import PyPDF2
from docx import Document

load_dotenv()

app = Flask(__name__)
scorer = CVScorer(
    groq_api_key=os.getenv('GROQ_API_KEY'),
    gemini_api_key=os.getenv('GEMINI_API_KEY')
)

def extract_text_from_file(file):
    filename = file.filename.lower()
    
    if filename.endswith('.pdf'):
        reader = PyPDF2.PdfReader(file)
        text = ""
        for page in reader.pages:
            text += page.extract_text()
        return text
    
    elif filename.endswith('.docx'):
        doc = Document(file)
        text = ""
        for paragraph in doc.paragraphs:
            text += paragraph.text + "\n"
        return text
    
    elif filename.endswith('.txt'):
        return file.read().decode('utf-8')
    
    else:
        raise ValueError("Định dạng file không được hỗ trợ")

@app.route('/', methods=['GET'])
def home():
    return render_template('index.html')

@app.route('/upload-cv', methods=['POST'])
def upload_cv():
    try:
        if 'cv_file' not in request.files:
            return jsonify({'error': 'Không có file được upload'}), 400
        
        file = request.files['cv_file']
        if file.filename == '':
            return jsonify({'error': 'Chưa chọn file'}), 400
        
        cv_text = extract_text_from_file(file)
        
        # Kiểm tra xem có tiêu chí lọc không
        criteria_json = request.form.get('criteria')
        if criteria_json:
            import json
            criteria = json.loads(criteria_json)
            result = scorer.score_and_filter_cv(cv_text, criteria)
            return jsonify(result)
        else:
            return jsonify({'error': 'Thiếu tiêu chí lọc CV'}), 400
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/filter-cv', methods=['POST'])
def filter_cv():
    try:
        data = request.json
        cv_text = data.get('cv_text', '')
        criteria = data.get('criteria', {})
        
        if not cv_text:
            return jsonify({'error': 'CV text is required'}), 400
        
        if not criteria:
            return jsonify({'error': 'Criteria is required'}), 400
            
        result = scorer.score_and_filter_cv(cv_text, criteria)
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/batch-filter', methods=['POST'])
def batch_filter():
    try:
        data = request.json
        cv_list = data.get('cv_list', [])
        criteria = data.get('criteria', {})
        
        if not cv_list:
            return jsonify({'error': 'CV list is required'}), 400
        
        if not criteria:
            return jsonify({'error': 'Criteria is required'}), 400
        
        results = {
            'dat': [],
            'khong_dat': []
        }
        
        for i, cv_text in enumerate(cv_list):
            result = scorer.score_and_filter_cv(cv_text, criteria)
            cv_result = {
                'index': i,
                'status': result['status'],
                'pass_rate': result['pass_rate'],
                'message': result['message']
            }
            
            if result['status'] == 'dat':
                results['dat'].append(cv_result)
            else:
                results['khong_dat'].append(cv_result)
        
        return jsonify(results)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/score-cv', methods=['POST'])
def score_cv():
    try:
        data = request.json
        cv_text = data.get('cv_text', '')
        
        if not cv_text:
            return jsonify({'error': 'CV text is required'}), 400
            
        result = scorer.score_cv(cv_text)
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'OK'})

if __name__ == '__main__':
    app.run(debug=True, port=5000)