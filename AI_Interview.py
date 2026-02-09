import streamlit as st
import PyPDF2
import google.generativeai as genai
import re
import os

# ======================= Gemini API 설정 =======================
# API 키 초기화
api_key = os.getenv("GOOGLE_API_KEY")
model = None
if api_key:
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")
    except Exception as e:
        st.error(f"API 키 설정 오류: {e}")
        model = None

# ======================= 세션 상태 초기화 =======================
for key, value in {
    "page": "upload",
    "resume_text": "",
    "pdf_ok": False,
    "aptitude_done": False,
    "aptitude_pass": False,
    "questions": [],
    "current_q": 0,
    "chat_history": [],
    "last_question": None,
    "evaluation_done": False
}.items():
    if key not in st.session_state:
        st.session_state[key] = value

# ======================== CSS ========================
st.markdown("""
<style>
/* 전체 배경 그라데이션 */
.stApp {
    background: linear-gradient(135deg, #ece9e6, #ffffff);
    font-family: 'Apple SD Gothic Neo', sans-serif;
    color: #2c3e50;
}

/* 제목 스타일 */
h1, h2, h3 {
    text-align: center;
    font-weight: 800;
    color: #34495e;
}

/* 버튼 스타일 */
.stButton > button {
    width: 100%;
    background: linear-gradient(90deg, #6a11cb, #2575fc);
    color: #fff;
    font-weight: 700;
    font-size: 16px;
    padding: 12px;
    border-radius: 12px;
    border: none;
    transition: all 0.3s ease;
    box-shadow: 0 5px 15px rgba(0,0,0,0.1);
}

.stButton > button:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 20px rgba(0,0,0,0.15);
}

/* PDF 업로드 박스 */
.stFileUploader > div {
    border: 2px dashed #6a11cb;
    border-radius: 12px;
    padding: 15px;
    background-color: #f7f8fa;
}

/* 질문 박스 */
.question-item {
    font-size: 1.1em;
    font-weight: 700;
    color: #2c3e50;
    margin-bottom: 10px;
    padding: 15px 20px;
    background: #ffffff;
    border-left: 6px solid #6a11cb;
    border-radius: 12px;
    box-shadow: 0 3px 10px rgba(0,0,0,0.08);
}

/* 라디오 버튼 가로 정렬 */
[data-testid="stRadio"] > div[role="radiogroup"] {
    display: flex !important;
    flex-wrap: wrap !important;
    gap: 15px !important;
}

/* 면접 대화 박스 */
.chat-box {
    background-color: #f8f9fa;
    border-radius: 12px;
    padding: 20px;
    box-shadow: 0 4px 12px rgba(0,0,0,0.08);
    margin-top: 20px;
}

/* 면접관 말풍선 */
.interviewer {
    background-color: #e3f2fd;
    color: #0d47a1;
    padding: 12px 18px;
    border-radius: 15px;
    margin-bottom: 12px;
    max-width: 80%;
}

/* 지원자 말풍선 */
.applicant {
    background-color: #6a11cb;
    color: #fff;
    padding: 12px 18px;
    border-radius: 15px;
    margin-bottom: 12px;
    margin-left: auto;
    max-width: 80%;
}

/* 답변 입력칸 */
div[data-baseweb="input"] > div {
    background-color: #fff !important;
    border: 2px solid #d1d9e6 !important;
    border-radius: 12px !important;
    padding: 8px !important;
    font-size: 16px !important;
    transition: all 0.2s ease;
}

div[data-baseweb="input"]:hover > div {
    border-color: #6a11cb !important;
    box-shadow: 0 0 8px rgba(106,17,203,0.3);
}

div[data-baseweb="input"]:focus-within > div {
    border-color: #2575fc !important;
    box-shadow: 0 0 10px rgba(37,117,252,0.4);
}

input {
    background-color: #fff !important;
    color: #2c3e50 !important;
    font-size: 16px !important;
    padding: 8px !important;
}
</style>
""", unsafe_allow_html=True)

# ======================== 1. PDF 업로드 페이지 ========================
if st.session_state.page == "upload":
    st.title("📄 이력서 PDF 업로드")
    uploaded_file = st.file_uploader("이력서를 PDF로 업로드하세요", type=["pdf"])
    
    if uploaded_file:
        try:
            reader = PyPDF2.PdfReader(uploaded_file)
            text = "".join([page.extract_text() for page in reader.pages])
            st.session_state.resume_text = text
            st.success("PDF 읽기 성공!")
            st.session_state.pdf_ok = True
        except:
            st.error("PDF 읽기 실패")
            st.session_state.pdf_ok = False

    # PDF 읽기 성공 시 버튼 활성화
    if st.session_state.pdf_ok:
        if st.button("인적성 검사"):
            st.session_state.page = "aptitude"
            st.rerun()
# ======================== 2. 인적성 검사 페이지 ========================
elif st.session_state.page == "aptitude":
    # 인적성 검사 질문 리스트 (30개 항목)
    questions = [
        {"question": "1. 팀워크를 중요하게 생각한다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "2. 문제 해결에 대한 접근 방식은 논리적이고 체계적이다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "3. 새로운 기술을 배우는 것을 즐긴다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "4. 여러 가지 일을 동시에 처리하는 능력이 뛰어나다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "5. 업무로 주어진 일에 대한 시간 관리에 자신이 있다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "6. 변화에 대한 적응력이 뛰어나다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "7. 나는 어려운 상황에서도 침착하게 대처할 수 있다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "8. 나는 자신의 감정을 잘 관리한다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "9. 내가 맡은 일을 끝까지 완수하는 편이다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "10. 나는 문제를 원리에 입각하여 창의적으로 해결하려고 노력한다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "11. 나는 새로운 사람들과의 소통을 즐긴다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "12. 나는 목표 달성에 대한 강한 의지를 가지고 있다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "13. 나는 혼자서 일을 처리하는 것보다 여러 사람과 일을 하는 것을 선호한다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "14. 나는 피드백을 적극적으로 받아들이고 개선하려고 한다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "15. 나는 자신이 잘못했을 때 책임을 질 수 있다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "16. 나는 여러 사람으로 부터 다양한 의견을 수용하고 조율하는 능력이 있다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "17. 나는 여러 업무의 우선순위를 잘 매길 수 있다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "18. 나는 빠르게 변하는 상황에 능숙하게 대처할 수 있다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "19. 나는 나의 한계를 인식하고 개선하려고 노력한다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "20. 나는 자신에게 도전적인 목표를 설정하고 달성하려고 한다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "21. 나는 새로운 지식을 습득한 것을 이용하여 활용하는 것을 즐긴다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "22. 나는 복잡한 문제를 단계별로 분석하여 해결할 수 있다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "23. 나는 실수를 했을 때 인정하고 수정한다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "24. 나는 다양한 사람들과 효과적으로 의사소통할 수 있다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "25. 나는 상대방의 의견을 경청하고 이해하려고 노력한다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "26. 나는 장기적인 목표를 설정하고 꾸준히 추진한다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "27. 나는 예상치 못한 상황에서도 빠르게 대응할 수 있다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "28. 나는 지속적으로 자신의 능력을 향상시키기 위해 노력한다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "29. 나는 학습한 내용을 실제 업무에 적용하는 능력이 뛰어나다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        {"question": "30. 나는 스트레스 상황에서도 감정을 통제하고 업무를 수행할 수 있다.", "options": ["매우 동의", "동의", "보통", "반대", "매우 반대"]},
        ]

    # 응답 점수 변환 함수
    def get_response_score(response):
        if response == "매우 동의":
            return 5
        elif response == "동의":
            return 4
        elif response == "보통":
            return 3
        elif response == "반대":
            return 2
        elif response == "매우 반대":
            return 1
        return 0

    # 점수 계산 함수 (응답에 따라 점수 부여)
    def calculate_score(responses):
        score = 0
        for response in responses:
            score += get_response_score(response)
        return score

    # 전체 영역 점수 표시 함수
    def display_category_scores(analysis):
        """전체 영역 점수를 가로 막대 그래프로 표시하는 함수"""
        st.write("#### 📋 전체 영역 점수")
    
        # 정렬된 데이터 준비
        sorted_categories = sorted(analysis.items(), key=lambda x: x[1]['percentage'], reverse=True)
    
        # 가로 막대 그래프 표시
        st.write("**백분율 (%)**")
        for category, data in sorted_categories:
            percentage = data["percentage"]
        
            # 색상 결정
            if percentage >= 90:
                bar_color = "#03A9F4"  # 하늘색
                emoji = "🔵"
            elif percentage >= 70:
                bar_color = "#4CAF50"  # 초록색
                emoji = "🟢"
            elif percentage >= 50:
                bar_color = "#FFC107"  # 노란색
                emoji = "🟡"
            else:
                bar_color = "#F44336"  # 빨간색
                emoji = "🔴"
        
            # 각 막대를 개별적으로 렌더링 (글자 옆에 막대바 배치)
            st.markdown(f"""
            <div style="margin-bottom: 20px; display: flex; align-items: center; gap: 15px;">
                <span style="font-weight: bold; font-size: 14px; width: 180px; flex-shrink: 0;">{emoji} {category}</span>
                <div style="flex: 1; background-color: #e0e0e0; border-radius: 8px; height: 30px; overflow: hidden; position: relative; display: flex; align-items: center;">
                    <div style="width: {percentage}%; background-color: {bar_color}; height: 100%; border-radius: 8px; transition: width 0.3s ease; display: flex; align-items: center; justify-content: flex-end; padding-right: 10px;">
                        <span style="color: white; font-weight: bold; font-size: 12px;">{data['score']}/{data['max_score']}</span>
                    </div>
                </div>
                <span style="font-weight: bold; color: {bar_color}; font-size: 14px; min-width: 60px; text-align: right;">{percentage:.1f}%</span>
            </div>
            """, unsafe_allow_html=True)

    # 특성 영역별 분석 함수
    def analyze_characteristics(questions, responses):
        # 특성 영역별 질문 인덱스 (0부터 시작)
        characteristics = {
            "팀워크": [0, 12, 15],  # 1, 13, 16번
            "문제 해결 능력": [1, 9, 21],  # 2, 10, 22번
            "학습 능력": [2, 20, 28],  # 3, 21, 29번
            "시간 관리/다중 작업": [3, 4, 16],  # 4, 5, 17번
            "적응력": [5, 17, 26],  # 6, 18, 27번
            "감정 관리": [6, 7, 29],  # 7, 8, 30번
            "책임감": [8, 14, 22],  # 9, 15, 23번
            "소통 능력": [10, 23, 24],  # 11, 24, 25번
            "목표 지향성": [11, 19, 25],  # 12, 20, 26번
            "자기계발": [13, 18, 27],  # 14, 19, 28번
        }
    
        analysis = {}
        for category, indices in characteristics.items():
            category_score = 0
            category_max = 0
            category_responses = []
        
            for idx in indices:
                if idx < len(responses):
                    response = responses[idx]
                    score = get_response_score(response)
                    category_score += score
                
                    # 최대 점수 계산
                    question = questions[idx]
                    if "매우 동의" in question["options"]:
                        category_max += 5
                    else:
                        category_max += 3
                
                    category_responses.append({
                        "question": question["question"],
                        "response": response,
                        "score": score
                    })
        
            # 백분율 계산
            percentage = (category_score / category_max * 100) if category_max > 0 else 0
        
            analysis[category] = {
                "score": category_score,
                "max_score": category_max,
                "percentage": percentage,
                "responses": category_responses
            }
    
        return analysis

    # Streamlit 웹 앱 구성
    st.title("인적성 검사")

    # 문제 항목에만 CSS 적용
    st.markdown("""
<style>
    /* 문제 항목(질문) 스타일만 적용 */
    .question-item {
        font-size: 1.2em;
        font-weight: 700;
        color: #2c3e50;
        margin-bottom: -5px !important;
        padding: 10px 10px 5px 10px !important;
        background-color: #f8f9fa;
        border-left: 4px solid #667eea;
        border-radius: 5px;
    }
    
    /* 라디오 버튼을 가로로 배치 */
    [data-testid="stRadio"] > div[role="radiogroup"] {
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: wrap !important;
        gap: 10px !important;
    }
    
    /* 라디오 버튼 각 항목을 인라인으로 배치 */
    [data-testid="stRadio"] > div[role="radiogroup"] > div {
        display: inline-flex !important;
        margin-right: 10px !important;
    }
    
    /* 질문과 답변 사이 간격 최대한 줄이기 */
    [data-testid="stRadio"] {
        margin-top: -10px !important;
        margin-bottom: 20px !important;
        padding-top: 0px !important;
    }
    
    /* 라디오 버튼 컨테이너의 상단 패딩 제거 */
    [data-testid="stRadio"] > div {
        padding-top: 0px !important;
        margin-top: 0px !important;
    }
    
    /* 질문 다음 요소와의 간격 최소화 */
    .element-container {
        margin-top: 0px !important;
    }
</style>
    """, unsafe_allow_html=True)

    # 사용자의 응답을 저장할 리스트
    if 'responses' not in st.session_state:
        st.session_state.responses = []

    # 특성 영역별 분석 화면이 아닐 때만 질문 목록 표시
    if not st.session_state.get('show_analysis', False):
        responses = []
        # 각 질문을 출력하고 사용자 응답 받기
        for idx, question in enumerate(questions):
            st.markdown(f'<div class="question-item">{question["question"]}</div>', unsafe_allow_html=True)
            # 세션 상태에 저장된 응답이 있으면 해당 인덱스를 찾아서 기본값으로 설정
            saved_response = None
            if 'responses' in st.session_state and idx < len(st.session_state.responses):
                saved_response = st.session_state.responses[idx]
            
            # 저장된 응답이 있으면 해당 옵션의 인덱스를 찾음
            default_index = None
            if saved_response is not None and saved_response in question["options"]:
                default_index = question["options"].index(saved_response)
            
            # 라디오 버튼 표시 (저장된 응답이 있으면 기본값으로 설정)
            response = st.radio("", question["options"], key=f"question_{idx}", index=default_index)
            responses.append(response)
        st.session_state.responses = responses
    else:
        responses = st.session_state.responses

    # 세션 상태 초기화
    if 'show_interview_button' not in st.session_state:
        st.session_state.show_interview_button = False
    if 'show_analysis' not in st.session_state:
        st.session_state.show_analysis = False
    if 'analysis_data' not in st.session_state:
        st.session_state.analysis_data = None
    if 'total_score' not in st.session_state:
        st.session_state.total_score = 0

    # 특성 영역별 분석 화면 표시 여부 확인
    if st.session_state.show_analysis and st.session_state.analysis_data:
        # 총점 표시 (화면의 제일 처음에 배치)
        if st.session_state.total_score > 0:
            st.write(f"### 총점: {st.session_state.total_score}점 / 150점")
            
            # 기본 평가
            score = st.session_state.total_score
            if score >= 75:
                st.write("**우수한 인적성!** 팀워크와 문제 해결 능력이 뛰어나며, 변화를 잘 받아들이고 효과적으로 대처할 수 있습니다.")
            elif score >= 60:
                st.write("**좋은 인적성!** 다소 개선이 필요할 수 있지만, 다양한 상황에서 잘 대처할 수 있는 능력을 가지고 있습니다.")
            elif score >= 45:
                st.write("**보통 수준의 인적성!** 다소 발전이 필요하지만, 노력으로 향상시킬 수 있습니다.")
            else:
                st.write("**더 많은 훈련이 필요합니다.** 발전을 위한 노력이 필요할 것입니다.")
            
            st.divider()
        
        # 특성 영역별 분석 화면
        st.write("### 📊 특성 영역별 분석")
        analysis = st.session_state.analysis_data
        
        # 강점과 약점 분류
        strengths = []
        weaknesses = []
        
        for category, data in analysis.items():
            percentage = data["percentage"]
            if percentage >= 70:
                strengths.append((category, percentage))
            elif percentage < 50:
                weaknesses.append((category, percentage))
        
        # 강점 표시
        if strengths:
            st.write("#### 💪 강점 영역")
            for category, percentage in sorted(strengths, key=lambda x: x[1], reverse=True):
                category_data = analysis[category]
                st.write(f"- **{category}**: {percentage:.1f}% ({category_data['score']}/{category_data['max_score']}점)")
                # 해당 영역의 주요 응답 표시
                for resp_data in category_data["responses"]:
                    st.write(f"  - {resp_data['question']} → {resp_data['response']} ({resp_data['score']}점)")
        
        # 약점 표시
        if weaknesses:
            st.write("#### ⚠️ 개선이 필요한 영역")
            for category, percentage in sorted(weaknesses, key=lambda x: x[1]):
                category_data = analysis[category]
                st.write(f"- **{category}**: {percentage:.1f}% ({category_data['score']}/{category_data['max_score']}점)")
                # 해당 영역의 주요 응답 표시
                for resp_data in category_data["responses"]:
                    st.write(f"  - {resp_data['question']} → {resp_data['response']} ({resp_data['score']}점)")
        
        # 전체 영역 점수 막대 그래프 표시
        st.divider()
        if st.session_state.analysis_data:
            display_category_scores(st.session_state.analysis_data)
        
        # 되돌아가기 버튼
        if st.button("되돌아가기"):
            st.session_state.show_analysis = False
            st.rerun()
    else:
        # 검사 종료 후 결과 표시
        # 버튼을 가로로 나열하기 위한 컬럼 레이아웃 (특성 영역별 분석 버튼 너비 확대, 면접시작 버튼 왼쪽 이동)
        col_btn1, col_btn2, col_btn3, col_btn4 = st.columns([2, 3, 2, 5])
        
        with col_btn1:
            if st.button("답변 완료"):
                # 모든 질문에 답변이 있는지 확인
                if None in responses or len(responses) < len(questions):
                    st.warning("⚠️ 모든 항목에 답변을 해야 면접을 시작할 수 있습니다.")
                else:
                    score = calculate_score(responses)
                    st.session_state.total_score = score
                    st.session_state.analysis_data = analyze_characteristics(questions, responses)
                    st.session_state.show_interview_button = True
                    st.rerun()
        
        # 결과가 표시된 후 버튼들 표시
        if st.session_state.show_interview_button:
            # 버튼 스타일 설정 (높이 통일 및 특성 영역별 분석 버튼 너비 조정)
            st.markdown("""
            <style>
            /* 인적성 검사 페이지의 모든 버튼 높이 통일 */
            .stButton > button {
                height: 38px !important;
                min-height: 38px !important;
            }
            /* 특성 영역별 분석 버튼 너비 조정 (분석 글자까지 포함) */
            div[data-testid="column"]:nth-of-type(2) .stButton > button {
                width: 100% !important;
                white-space: nowrap !important;
            }
            /* 면접시작 버튼을 왼쪽으로 1cm 이동 */
            div[data-testid="column"]:nth-of-type(3) .stButton {
                margin-left: -1cm !important;
            }
            </style>
            """, unsafe_allow_html=True)
            
            with col_btn2:
                if st.session_state.total_score > 0 and st.session_state.total_score >= 65:
                    if st.button("특성 영역별 분석", key="analysis_btn"):
                        st.session_state.show_analysis = True
                        st.rerun()
            
            with col_btn3:
                if st.session_state.total_score > 0 and st.session_state.total_score >= 65:
                    if st.button("면접시작", key="interview_btn"):
                        st.session_state.page = "interview"
                        st.rerun()
            
            # 간단한 안내 메시지만 표시
            st.info("💡 상세한 분석과 총점을 보려면 '특성 영역별 분석' 버튼을 클릭하세요.")
            
            # 65점 미만일 경우 불합격 메시지만 표시
            if st.session_state.total_score > 0 and st.session_state.total_score < 65:
                st.markdown("""
                <div style="display: flex; align-items: center; justify-content: center; padding: 10px;">
                    <span style="font-size: 24px; margin-right: 8px;">❌</span>
                    <span style="font-weight: bold; color: #d32f2f;">인적성 검사 불합격</span>
                </div>
                """, unsafe_allow_html=True)





# ======================== 3. 면접 페이지 ========================
elif st.session_state.page == "interview":
    st.title("🧑‍💼 AI 면접관")
    
    # API 키 확인 및 설정
    if not api_key:
        st.warning("⚠️ Google API 키가 설정되지 않았습니다.")
        st.info("면접 기능을 사용하려면 Google Gemini API 키가 필요합니다.")
        api_key_input = st.text_input("Google API 키를 입력하세요:", type="password", key="api_key_input")
        if api_key_input:
            try:
                genai.configure(api_key=api_key_input)
                model = genai.GenerativeModel("gemini-2.0-flash")
                st.session_state.api_key = api_key_input
                st.success("API 키가 설정되었습니다!")
                st.rerun()
            except Exception as e:
                st.error(f"API 키 설정 오류: {e}")
        st.stop()
    else:
        # 세션에 저장된 API 키가 있으면 사용
        if 'api_key' in st.session_state and st.session_state.api_key:
            try:
                genai.configure(api_key=st.session_state.api_key)
                model = genai.GenerativeModel("gemini-2.0-flash")
            except:
                pass
    
    # 모델이 없으면 에러
    if model is None:
        st.error("API 키를 설정해주세요.")
        st.stop()
    
    # 면접 질문 생성
    if not st.session_state.questions:
        prompt = f"""다음 이력서를 바탕으로 면접관이 지원자에게 던질 질문 3~5개를 생성해줘.
질문은 직무 관련성과 인성, 경험을 골고루 포함하고 자연스럽게 말해줘.

이력서:
{st.session_state.resume_text}
"""
        try:
            response = model.generate_content(prompt)
            raw_questions = response.text.strip().split("\n")
            st.session_state.questions = [re.sub(r"^[\d\.\)\-\sQq]+", "", q).strip() for q in raw_questions if q.strip()]
            st.session_state.chat_history = [("면접관", "안녕하세요. 이력서를 잘 봤습니다. 몇 가지 질문을 드릴게요.")]
            st.session_state.current_q = 0
            st.session_state.last_question = None
        except Exception as e:
            st.error(f"면접 질문 생성 중 오류가 발생했습니다: {e}")
            st.info("API 키를 확인하거나 잠시 후 다시 시도해주세요.")
            st.stop()

    # 질문-답변 루프
    if st.session_state.current_q < len(st.session_state.questions):
        question = st.session_state.questions[st.session_state.current_q]
        if st.session_state.last_question != question:
            st.session_state.chat_history.append(("면접관", question))
            st.session_state.last_question = question
        st.markdown(f"**질문 {st.session_state.current_q + 1}:** {question}")
        answer = st.text_input("답변을 입력하세요", key=f"answer_{st.session_state.current_q}")
        if st.button("답변 제출"):
            if answer.strip():
                st.session_state.chat_history.append(("지원자", answer.strip()))
                st.session_state.current_q += 1
                st.session_state.last_question = None
                st.rerun()
            else:
                st.warning("답변을 입력해주세요.")

    # 면접 종료 및 평가
    else:
        st.success("면접 종료!")
        if not st.session_state.evaluation_done and st.button("면접 평가 받기"):
            all_dialogue = "\n".join([f"{speaker}: {msg}" for speaker, msg in st.session_state.chat_history])
            eval_prompt = f"""다음은 이력서와 면접 대화입니다. 이를 바탕으로 지원자에 대한 간단한 평가를 해줘.

이력서:
{st.session_state.resume_text}

면접 대화:
{all_dialogue}
"""
            eval_response = model.generate_content(eval_prompt)
            st.markdown("### 📝 면접 평가")
            st.write(eval_response.text)
            st.session_state.evaluation_done = True

    # 대화 기록 출력
    if st.session_state.chat_history:
        st.markdown("### 💬 대화 기록")
        for speaker, msg in st.session_state.chat_history:
            css_class = "interviewer" if speaker == "면접관" else "applicant"
            st.markdown(f"<div class='{css_class}'><b>{speaker}:</b> {msg}</div>", unsafe_allow_html=True)