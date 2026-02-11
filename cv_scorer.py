import json
import requests
import re
import unicodedata
from typing import Dict, Any

class CVScorer:
    def __init__(self, groq_api_key: str = None, gemini_api_key: str = None):
        self.groq_api_key = groq_api_key
        self.gemini_api_key = gemini_api_key
        self.use_ai = groq_api_key is not None or gemini_api_key is not None
    
    def _normalize_text(self, text: str) -> str:
        """Chuẩn hóa text: loại bỏ dấu gạch ngang, khoảng trắng thừa"""
        return re.sub(r'[-_\s]+', '', text.lower())
    
    def _remove_accents(self, text: str) -> str:
        """Loại bỏ dấu tiếng Việt"""
        nfd = unicodedata.normalize('NFD', text)
        return ''.join([c for c in nfd if unicodedata.category(c) != 'Mn'])
        
    def filter_cv_by_criteria(self, cv_text: str, criteria: Dict[str, Any]) -> Dict[str, Any]:
        """Lọc CV theo tiêu chí nhà tuyển dụng - Chỉ trả về đạt/không đạt"""
        cv_lower = cv_text.lower()
        result = {
            "status": "dat",
            "criteria_check": {},
            "reason": [],
            "total_criteria": 0,
            "passed_criteria": 0
        }
        
        # Kiểm tra GPA
        if "min_gpa" in criteria:
            min_gpa = criteria["min_gpa"]
            gpa_patterns = [r'gpa[:\s]*([0-9]\.[0-9]+)', r'điểm[\s]*tb[:\s]*([0-9]\.[0-9]+)', r'cpa[:\s]*([0-9]\.[0-9]+)']
            found_gpa = None
            
            for pattern in gpa_patterns:
                match = re.search(pattern, cv_lower)
                if match:
                    found_gpa = float(match.group(1))
                    break
            
            result["total_criteria"] += 1
            if found_gpa is None:
                result["criteria_check"]["gpa"] = {"status": "khong_dat"}
                result["reason"].append("Không có GPA")
            elif found_gpa < min_gpa:
                result["criteria_check"]["gpa"] = {"status": "khong_dat"}
                result["reason"].append(f"GPA không đủ")
            else:
                result["criteria_check"]["gpa"] = {"status": "dat"}
                result["passed_criteria"] += 1
        
        # Kiểm tra vị trí công việc
        if "required_position" in criteria:
            required_positions = [pos.lower() for pos in criteria["required_position"]]
            cv_normalized = self._normalize_text(cv_text)
            
            found_position = False
            for pos in required_positions:
                # So sánh cả bản gốc và bản chuẩn hóa
                if pos in cv_lower or self._normalize_text(pos) in cv_normalized:
                    found_position = True
                    break
            
            result["total_criteria"] += 1
            if found_position:
                result["criteria_check"]["position"] = {"status": "dat"}
                result["passed_criteria"] += 1
            else:
                result["criteria_check"]["position"] = {"status": "khong_dat"}
                result["reason"].append("Vị trí không phù hợp")
        
        # Kiểm tra level kinh nghiệm
        if "required_level" in criteria:
            required_levels = [level.lower() for level in criteria["required_level"]]
            level_keywords = ['Intern', 'Fresher', 'Middle', 'Junior','Senior']
            
            found_level = False
            for level in required_levels:
                if level in cv_lower:
                    found_level = True
                    break
            
            # Kiểm tra các từ khóa chung
            if not found_level:
                found_level = any(keyword in cv_lower for keyword in level_keywords)
            
            result["total_criteria"] += 1
            if found_level:
                result["criteria_check"]["level"] = {"status": "dat"}
                result["passed_criteria"] += 1
            else:
                result["criteria_check"]["level"] = {"status": "khong_dat"}
                result["reason"].append("Level không phù hợp")
        
        # Kiểm tra kỹ năng bắt buộc
        if "required_skills" in criteria:
            required_skills = [skill.lower() for skill in criteria["required_skills"]]
            found_skills = [skill for skill in required_skills if skill in cv_lower]
            missing_skills = [skill for skill in required_skills if skill not in cv_lower]
            
            result["total_criteria"] += 1
            skill_percentage = len(found_skills) / len(required_skills) if required_skills else 0
            
            result["criteria_check"]["skills"] = {
                "status": "dat" if skill_percentage >= 0.7 else "khong_dat",
                "percentage": f"{skill_percentage:.0%}"
            }
            
            if skill_percentage >= 0.7:
                result["passed_criteria"] += 1
            else:
                result["reason"].append(f"Kỹ năng chỉ đạt {skill_percentage:.0%}")
        
        # Kiểm tra địa chỉ - TIÊU CHÍ BẮT BUỘC
        if "preferred_location" in criteria:
            cv_no_accent = self._remove_accents(cv_lower)
            
            # Từ khóa địa điểm (không dấu, loại bỏ khoảng trắng)
            location_keywords = {
                'hanoi': ['hanoi', 'ha noi', 'hn', 'hoankiem', 'hoan kiem', 'badinh', 'ba dinh', 'caugiay', 'cau giay', 'dongda', 'dong da', 'haibatrung', 'hai ba trung', 'hoangmai', 'hoang mai', 'longbien', 'long bien', 'tayho', 'tay ho', 'thanhxuan', 'thanh xuan'],
                'hochiminh': ['hochiminh', 'ho chi minh', 'hcm', 'saigon', 'sai gon', 'tphcm', 'tp hcm', 'quan1', 'quan 1', 'quan2', 'quan 2', 'quan3', 'quan 3', 'quan4', 'quan 4', 'quan5', 'quan 5', 'quan6', 'quan 6', 'quan7', 'quan 7', 'quan8', 'quan 8', 'quan9', 'quan 9', 'quan10', 'quan 10', 'quan11', 'quan 11', 'quan12', 'quan 12', 'binhthanh', 'binh thanh', 'govap', 'go vap', 'phunhuan', 'phu nhuan', 'tanbinh', 'tan binh', 'thuduc', 'thu duc', 'tanphu', 'tan phu', 'binhtan', 'binh tan'],
                'danang': ['danang', 'da nang', 'dn', 'haichau', 'hai chau', 'thanhkhe', 'thanh khe', 'sontra', 'son tra', 'nguhanhson', 'ngu hanh son', 'lienchieu', 'lien chieu', 'camle', 'cam le']
            }
            
            result["total_criteria"] += 1
            location_matched = False
            
            print(f"\n=== DEBUG LOCATION ===")
            print(f"CV (no accent, first 500 chars): {cv_no_accent[:500]}")
            print(f"Preferred locations: {criteria['preferred_location']}")
            
            # Kiểm tra từng tiêu chí địa điểm
            for pref_location in criteria["preferred_location"]:
                pref_normalized = self._remove_accents(pref_location.lower().strip())
                pref_no_space = pref_normalized.replace(' ', '')
                
                print(f"\nChecking: '{pref_location}' -> normalized: '{pref_normalized}' -> no space: '{pref_no_space}'")
                
                # Kiểm tra khớp trực tiếp (có và không có khoảng trắng)
                if pref_normalized in cv_no_accent or pref_no_space in cv_no_accent.replace(' ', ''):
                    print(f"  -> MATCHED directly!")
                    location_matched = True
                    break
                
                # Kiểm tra khớp với keywords mở rộng
                for city, keywords in location_keywords.items():
                    if pref_normalized in keywords or pref_no_space in [k.replace(' ', '') for k in keywords]:
                        print(f"  -> Found in keywords of city: {city}")
                        # Kiểm tra CV có chứa bất kỳ keyword nào của thành phố này
                        for kw in keywords:
                            if kw in cv_no_accent or kw.replace(' ', '') in cv_no_accent.replace(' ', ''):
                                print(f"    -> CV contains keyword: '{kw}'")
                                location_matched = True
                                break
                        if location_matched:
                            break
                
                if location_matched:
                    break
            
            print(f"\nFinal result: {location_matched}")
            print(f"======================\n")
            
            if location_matched:
                result["criteria_check"]["location"] = {"status": "dat"}
                result["passed_criteria"] += 1
            else:
                result["criteria_check"]["location"] = {"status": "khong_dat"}
                result["reason"].append("Dia diem khong phu hop")
                result["status"] = "khong_dat"
                result["pass_rate"] = "0%"
                return result
        
        # Tính tỷ lệ đạt yêu cầu
        pass_rate = result["passed_criteria"] / result["total_criteria"] if result["total_criteria"] > 0 else 0
        result["pass_rate"] = f"{pass_rate:.0%}"
        
        # Đạt nếu >= 70% tiêu chí
        result["status"] = "dat" if pass_rate >= 0.7 else "khong_dat"
        
        return result
        
    def score_cv_with_ai(self, cv_text: str) -> Dict[str, Any]:
        """Sử dụng AI để chấm điểm"""
        prompt = f"""
Chấm điểm CV cho vị trí INTERN theo tiêu chí sau (tổng 100 điểm):

0. Position - Vị trí công việc phù hợp (10 điểm):
   - Rõ ràng muốn làm intern/thực tập: 10 điểm
   - Có kinh nghiệm tương tự: 8 điểm
   - Chưa rõ nhưng có tiềm năng: 5 điểm
   - Không phù hợp: 0-3 điểm

1. GPA - Điểm trung bình học tập (25 điểm):
   - ≥ 3.6: 25 điểm
   - 3.2-3.59: 20 điểm  
   - 2.8-3.19: 15 điểm
   - 2.5-2.79: 10 điểm
   - < 2.5 hoặc không có: 5 điểm

2. Address - Vị trí địa lý (15 điểm):
   - Cùng thành phố lớn (Hà Nội, HCM, Đà Nẵng): 15 điểm
   - Remote/làm từ xa: 12 điểm
   - Gần/chấp nhận di chuyển: 8 điểm
   - Xa, onsite: 0-5 điểm

3. Level - Trình độ kinh nghiệm (20 điểm):
   - Có kinh nghiệm thực tế/dự án: 20 điểm
   - Có dự án học tập/cá nhân: 15 điểm
   - Mới bắt đầu nhưng có nền tảng: 10 điểm
   - Chưa có kinh nghiệm: 5 điểm

4. Skill - Kỹ năng liên quan (30 điểm):
   - Có ≥ 70% kỹ năng yêu cầu: 30 điểm
   - Có 40-69%: 20-25 điểm
   - Có < 40%: 10-15 điểm
   - Không liên quan: 0-8 điểm

CV cần chấm:
{cv_text}

Trả về CHÍNH XÁC format JSON sau:
{{
    "position": {{"diem": 8, "nhan_xet": "Nhận xét vị trí"}},
    "gpa": {{"diem": 17, "nhan_xet": "Nhận xét GPA"}},
    "address": {{"diem": 10, "nhan_xet": "Nhận xét địa chỉ"}},
    "level": {{"diem": 15, "nhan_xet": "Nhận xét trình độ"}},
    "skill": {{"diem": 22, "nhan_xet": "Nhận xét kỹ năng"}},
    "tong_diem": 72,
    "ket_luan": "Kết luận tổng thể"
}}"""
        
        # Thử Gemini trước với REST API
        if self.gemini_api_key:
            try:
                response = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={self.gemini_api_key}",
                    headers={"Content-Type": "application/json"},
                    json={
                        "contents": [{
                            "parts": [{"text": prompt}]
                        }]
                    }
                )
                
                if response.status_code == 200:
                    result = response.json()
                    content = result['candidates'][0]['content']['parts'][0]['text']
                    
                    # Tìm JSON trong response
                    start = content.find('{')
                    end = content.rfind('}') + 1
                    
                    if start != -1 and end > start:
                        json_text = content[start:end]
                        result = json.loads(json_text)
                        result['ai_provider'] = 'Gemini'
                        return result
            except Exception as e:
                print(f"Gemini Error: {e}, trying Groq...")
        
        # Dùng Groq nếu Gemini lỗi
        if self.groq_api_key:
            try:
                response = requests.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.groq_api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "llama3-8b-8192",
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.3
                    }
                )
                
                if response.status_code == 200:
                    result = response.json()
                    content = result['choices'][0]['message']['content']
                    
                    # Tìm JSON trong response
                    start = content.find('{')
                    end = content.rfind('}') + 1
                    
                    if start != -1 and end > start:
                        json_text = content[start:end]
                        result = json.loads(json_text)
                        result['ai_provider'] = 'Groq'
                        return result
            except Exception as e:
                print(f"Groq Error: {e}, fallback to rule-based")
        
        # Fallback nếu cả 2 AI không hoạt động
        return self.score_cv_detailed(cv_text)
    
    def score_cv_detailed(self, cv_text: str) -> Dict[str, Any]:
        """Chấm điểm chi tiết theo từng tiêu chí"""
        cv_lower = cv_text.lower()
        
        # 1. Position - Vị trí công việc (10 điểm)
        position_result = self._score_position(cv_lower)
        
        # 2. GPA - Điểm trung bình (25 điểm)
        gpa_result = self._score_gpa(cv_lower)
        
        # 3. Address - Vị trí địa lý (15 điểm)
        address_result = self._score_address(cv_lower)
        
        # 4. Level - Trình độ kinh nghiệm (20 điểm)
        level_result = self._score_level(cv_lower)
        
        # 5. Skill - Kỹ năng (30 điểm)
        skill_result = self._score_skills(cv_lower)
        
        tong_diem = (position_result["diem"] + gpa_result["diem"] + 
                    address_result["diem"] + level_result["diem"] + skill_result["diem"])
        
        return {
            "position": position_result,
            "gpa": gpa_result,
            "address": address_result,
            "level": level_result,
            "skill": skill_result,
            "tong_diem": tong_diem,
            "ket_luan": self._get_conclusion(tong_diem)
        }
    
    def _score_position(self, cv_lower: str) -> Dict[str, Any]:
        """Chấm điểm vị trí công việc (10 điểm)"""
        intern_keywords = ['intern', 'thực tập', 'internship', 'thực tập sinh']
        similar_keywords = ['fresher', 'entry level', 'junior', 'mới ra trường']
        potential_keywords = ['sinh viên', 'student', 'học', 'tốt nghiệp']
        
        # Kiểm tra các vị trí công việc cụ thể
        job_positions = [
            'backend developer', 'frontend developer', 'fullstack developer', 'full stack developer',
            'data analyst', 'data scientist', 'security engineer', 'devops engineer', 
            'mobile developer', 'qa engineer', 'software engineer', 'web developer',
            'python developer', 'java developer', 'javascript developer'
        ]
        
        cv_normalized = self._normalize_text(cv_lower)
        
        if any(keyword in cv_lower for keyword in intern_keywords):
            return {"diem": 10, "nhan_xet": "Rõ ràng muốn làm intern/thực tập"}
        elif any(pos in cv_lower or self._normalize_text(pos) in cv_normalized for pos in job_positions):
            return {"diem": 8, "nhan_xet": "Có kinh nghiệm tương tự"}
        elif any(keyword in cv_lower for keyword in similar_keywords):
            return {"diem": 8, "nhan_xet": "Có kinh nghiệm tương tự"}
        elif any(keyword in cv_lower for keyword in potential_keywords):
            return {"diem": 5, "nhan_xet": "Chưa rõ nhưng có tiềm năng"}
        else:
            return {"diem": 3, "nhan_xet": "Vị trí không rõ ràng"}
    
    def _score_gpa(self, cv_lower: str) -> Dict[str, Any]:
        """Chấm điểm GPA (25 điểm)"""
        gpa_patterns = [
            r'gpa[:\s]*([0-9]\.[0-9]+)',
            r'điểm[\s]*tb[:\s]*([0-9]\.[0-9]+)',
            r'cpa[:\s]*([0-9]\.[0-9]+)',
            r'điểm[\s]*trung[\s]*bình[:\s]*([0-9]\.[0-9]+)'
        ]
        
        for pattern in gpa_patterns:
            match = re.search(pattern, cv_lower)
            if match:
                gpa = float(match.group(1))
                if gpa >= 3.6:
                    return {"diem": 25, "nhan_xet": f"GPA xuất sắc: {gpa}"}
                elif gpa >= 3.2:
                    return {"diem": 20, "nhan_xet": f"GPA khá: {gpa}"}
                elif gpa >= 2.8:
                    return {"diem": 15, "nhan_xet": f"GPA trung bình khá: {gpa}"}
                elif gpa >= 2.5:
                    return {"diem": 10, "nhan_xet": f"GPA trung bình: {gpa}"}
                else:
                    return {"diem": 5, "nhan_xet": f"GPA thấp: {gpa}"}
        
        return {"diem": 5, "nhan_xet": "Không tìm thấy thông tin GPA"}
    
    def _score_address(self, cv_lower: str) -> Dict[str, Any]:
        """Chấm điểm địa chỉ (15 điểm)"""
        # Kiểm tra remote trước
        remote_keywords = ['remote', 'từ xa', 'online', 'work from home', 'wfh', 'làm việc từ xa', 'làm từ xa']
        if any(keyword in cv_lower for keyword in remote_keywords):
            return {"diem": 12, "nhan_xet": "Có thể làm việc từ xa"}
        
        # Kiểm tra thành phố lớn
        major_cities = {
            'hà nội': ['hà nội', 'hanoi', 'hn', 'thủ đô', 'hoàn kiếm', 'ba đình', 'cầu giấy', 'đống đa', 'hai bà trưng'],
            'hồ chí minh': ['hồ chí minh', 'hcm', 'sài gòn', 'saigon', 'tp hcm', 'quận 1', 'quận 2', 'quận 3', 'bình thạnh', 'thủ đức'],
            'đà nẵng': ['đà nẵng', 'da nang', 'đn', 'hải châu', 'thanh khê']
        }
        
        for city, keywords in major_cities.items():
            if any(keyword in cv_lower for keyword in keywords):
                return {"diem": 15, "nhan_xet": f"Ở thành phố lớn: {city.title()}"}
        
        # Kiểm tra sẵn sàng di chuyển
        move_keywords = ['sẵn sàng di chuyển', 'có thể di chuyển', 'chấp nhận di chuyển']
        if any(keyword in cv_lower for keyword in move_keywords):
            return {"diem": 8, "nhan_xet": "Sẵn sàng di chuyển"}
        
        return {"diem": 5, "nhan_xet": "Vị trí địa lý chưa rõ hoặc xa"}
    
    def _score_level(self, cv_lower: str) -> Dict[str, Any]:
        """Chấm điểm trình độ kinh nghiệm (20 điểm)"""
        # Kinh nghiệm thực tế
        real_exp_keywords = ['kinh nghiệm làm việc', 'work experience', 'làm việc tại', 'work at', 'thực tập tại', 'intern at']
        if any(keyword in cv_lower for keyword in real_exp_keywords):
            return {"diem": 20, "nhan_xet": "Có kinh nghiệm thực tế"}
        
        # Dự án thực tế
        project_keywords = ['dự án', 'project', 'xây dựng', 'phát triển', 'develop', 'build', 'tạo ra', 'create']
        if any(keyword in cv_lower for keyword in project_keywords):
            # Kiểm tra xem có phải dự án học tập không
            academic_keywords = ['dự án môn học', 'school project', 'đồ án', 'bài tập lớn']
            if any(keyword in cv_lower for keyword in academic_keywords):
                return {"diem": 15, "nhan_xet": "Có dự án học tập"}
            else:
                return {"diem": 18, "nhan_xet": "Có dự án cá nhân/thực tế"}
        
        # Nền tảng học tập
        foundation_keywords = ['học', 'study', 'course', 'khóa học', 'chứng chỉ', 'certificate']
        if any(keyword in cv_lower for keyword in foundation_keywords):
            return {"diem": 10, "nhan_xet": "Có nền tảng học tập"}
        
        return {"diem": 5, "nhan_xet": "Chưa có kinh nghiệm rõ ràng"}
    
    def _score_skills(self, cv_lower: str) -> Dict[str, Any]:
        """Chấm điểm kỹ năng (30 điểm)"""
        # Danh sách kỹ năng quan trọng cho intern
        required_skills = {
            'programming': ['python', 'java', 'javascript', 'c++', 'c#', 'php', 'go', 'rust'],
            'web': ['html', 'css', 'react', 'vue', 'angular', 'node.js', 'express'],
            'database': ['sql', 'mysql', 'postgresql', 'mongodb', 'sqlite'],
            'tools': ['git', 'github', 'docker', 'linux', 'aws', 'azure'],
            'mobile': ['android', 'ios', 'flutter', 'react native']
        }
        
        found_skills = []
        total_skills = 0
        
        for category, skills in required_skills.items():
            total_skills += len(skills)
            for skill in skills:
                if skill in cv_lower:
                    found_skills.append(skill)
        
        skill_percentage = len(found_skills) / total_skills
        
        if skill_percentage >= 0.7:
            return {"diem": 30, "nhan_xet": f"Kỹ năng xuất sắc: {len(found_skills)}/{total_skills} ({skill_percentage:.1%})"}
        elif skill_percentage >= 0.4:
            return {"diem": 23, "nhan_xet": f"Kỹ năng tốt: {len(found_skills)}/{total_skills} ({skill_percentage:.1%})"}
        elif skill_percentage >= 0.2:
            return {"diem": 15, "nhan_xet": f"Kỹ năng cơ bản: {len(found_skills)}/{total_skills} ({skill_percentage:.1%})"}
        else:
            return {"diem": 8, "nhan_xet": f"Kỹ năng hạn chế: {len(found_skills)}/{total_skills} ({skill_percentage:.1%})"}
    
    def _get_conclusion(self, total_score: int) -> str:
        """Đưa ra kết luận dựa trên tổng điểm"""
        if total_score >= 85:
            return "Ứng viên xuất sắc, rất phù hợp cho vị trí intern"
        elif total_score >= 70:
            return "Ứng viên tốt, phù hợp cho vị trí intern"
        elif total_score >= 55:
            return "Ứng viên khá, cần xem xét thêm"
        elif total_score >= 40:
            return "Ứng viên trung bình, có thể cân nhắc"
        else:
            return "Ứng viên chưa phù hợp với yêu cầu"
    
    def score_cv_rule_based(self, cv_text: str) -> Dict[str, Any]:
        """Rule-based scoring làm backup"""
        cv_lower = cv_text.lower()
        
        # 0. Position (10 điểm)
        position_score = 5  # Default
        position_keywords = ['intern', 'thực tập', 'internship', 'fresher', 'entry level', 'junior']
        if any(keyword in cv_lower for keyword in position_keywords):
            position_score = 10
        elif any(word in cv_lower for word in ['kinh nghiệm', 'experience', 'dự án', 'project']):
            position_score = 8
        
        # 1. GPA (25 điểm)
        gpa_score = 5  # Default
        gpa_patterns = [r'gpa[:\s]*([0-9]\.[0-9]+)', r'điểm[\s]*tb[:\s]*([0-9]\.[0-9]+)', r'cpa[:\s]*([0-9]\.[0-9]+)']
        for pattern in gpa_patterns:
            match = re.search(pattern, cv_lower)
            if match:
                gpa = float(match.group(1))
                if gpa >= 3.6: gpa_score = 25
                elif gpa >= 3.2: gpa_score = 20
                elif gpa >= 2.8: gpa_score = 15
                elif gpa >= 2.5: gpa_score = 10
                else: gpa_score = 5
                break
        
        # 2. Address (15 điểm)
        address_score = 5  # Default
        
        # Kiểm tra remote trước
        remote_keywords = ['remote', 'từ xa', 'online', 'work from home', 'wfh', 'làm việc từ xa']
        if any(keyword in cv_lower for keyword in remote_keywords):
            address_score = 12
        else:
            # Kiểm tra các thành phố lớn
            location_keywords = {
                'hà nội': ['hà nội', 'hanoi', 'hn', 'thủ đô', 'hoàn kiếm', 'ba đình', 'cầu giấy', 'đống đa'],
                'hồ chí minh': ['hồ chí minh', 'hcm', 'sài gòn', 'saigon', 'tp hcm', 'quận 1', 'quận 2', 'quận 3', 'bình thạnh', 'thủ đức'],
                'đà nẵng': ['đà nẵng', 'da nang', 'đn', 'hải châu', 'thanh khê']
            }
            
            for city, keywords in location_keywords.items():
                if any(keyword in cv_lower for keyword in keywords):
                    address_score = 15
                    break
        
        # 3. Level - Dựa trên kinh nghiệm/dự án (20 điểm)
        level_score = 5  # Default
        
        # Kiểm tra kinh nghiệm thực tế
        experience_keywords = ['kinh nghiệm', 'experience', 'làm việc tại', 'work at', 'internship', 'thực tập']
        project_keywords = ['dự án', 'project', 'xây dựng', 'phát triển', 'develop', 'build']
        
        has_experience = any(keyword in cv_lower for keyword in experience_keywords)
        has_projects = any(keyword in cv_lower for keyword in project_keywords)
        
        if has_experience:
            level_score = 20
        elif has_projects:
            level_score = 15
        elif any(word in cv_lower for word in ['học', 'study', 'course', 'khóa học']):
            level_score = 10
        
        # 4. Skills (30 điểm)
        required_skills = ['python', 'java', 'javascript', 'react', 'node.js', 'html', 'css', 'sql', 'git', 'c++', 'c#']
        found_skills = sum(1 for skill in required_skills if skill in cv_lower)
        skill_percentage = found_skills / len(required_skills)
        
        if skill_percentage >= 0.7: skill_score = 30
        elif skill_percentage >= 0.4: skill_score = 23
        elif skill_percentage >= 0.2: skill_score = 15
        else: skill_score = 8
        
        tong_diem = position_score + gpa_score + address_score + level_score + skill_score
        
        return {
            "position": {"diem": position_score, "nhan_xet": "Đánh giá vị trí công việc phù hợp"},
            "gpa": {"diem": gpa_score, "nhan_xet": "Đánh giá GPA dựa trên từ khóa"},
            "address": {"diem": address_score, "nhan_xet": "Đánh giá vị trí địa lý"},
            "level": {"diem": level_score, "nhan_xet": "Đánh giá trình độ kinh nghiệm"},
            "skill": {"diem": skill_score, "nhan_xet": f"Tìm thấy {found_skills}/{len(required_skills)} kỹ năng ({skill_percentage:.1%})"},
            "tong_diem": tong_diem,
            "ket_luan": "Đánh giá tự động dựa trên từ khóa" + (" (AI không khả dụng)" if not self.use_ai else "")
        }
        
    def score_and_filter_cv(self, cv_text: str, criteria: Dict[str, Any] = None) -> Dict[str, Any]:
        """Lọc CV theo tiêu chí - Trả về đạt/không đạt"""
        if not criteria:
            return {"error": "Thiếu tiêu chí lọc CV"}
        
        filter_result = self.filter_cv_by_criteria(cv_text, criteria)
        
        return {
            "status": filter_result["status"],
            "pass_rate": filter_result["pass_rate"],
            "criteria_check": filter_result["criteria_check"],
            "reason": filter_result["reason"],
            "message": f"CV {filter_result['status'].upper()} - Đạt {filter_result['pass_rate']} tiêu chí"
        }
        
    def score_cv(self, cv_text: str) -> Dict[str, Any]:
        if self.use_ai:
            return self.score_cv_with_ai(cv_text)
        else:
            return self.score_cv_detailed(cv_text)

def main():
    # Test
    groq_key = input("Nhập Groq API key (Enter để skip): ").strip()
    gemini_key = input("Nhập Gemini API key (Enter để skip): ").strip()
    
    scorer = CVScorer(
        groq_api_key=groq_key if groq_key else None,
        gemini_api_key=gemini_key if gemini_key else None
    )
    
    cv_sample = """
    Nguyễn Văn A
    Sinh viên năm 3 - Khoa Công nghệ Thông tin
    Địa chỉ: Hà Nội
    GPA: 3.5
    Mục tiêu: Tìm kiếm cơ hội thực tập (internship)
    
    Kỹ năng:
    - Python, Java, JavaScript
    - React, Node.js
    - Git, MySQL, HTML, CSS
    
    Dự án:
    - Website bán hàng online (React + Node.js)
    - Ứng dụng quản lý sinh viên (Java)
    
    Sở thích: Học công nghệ mới, tham gia hackathon
    """
    
    # Test chấm điểm
    print("=== CHẤM ĐIỂM CV ===")
    result = scorer.score_cv(cv_sample)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    # Test lọc CV
    print("\n=== LỌC CV THEO TIÊU CHÍ ===")
    criteria = {
        "min_gpa": 3.2,
        "required_skills": ["Python", "JavaScript"],
        "preferred_location": ["Hà Nội", "Hồ Chí Minh"],
        "required_position": ["intern", "thực tập"]
    }
    
    filter_result = scorer.score_and_filter_cv(cv_sample, criteria)
    print(json.dumps(filter_result, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()