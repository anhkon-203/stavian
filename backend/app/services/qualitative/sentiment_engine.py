import re
import logging

logger = logging.getLogger(__name__)

# Từ điển thuật ngữ tài chính - hóa chất với trọng số cảm xúc (Sentiment Scores)
# Giá trị từ -2.0 (cực kỳ giảm giá / tiêu cực) đến +2.0 (cực kỳ tăng giá / tích cực)
FINANCIAL_LEXICON = {
    # Tích cực (Bullish / Cầu tăng / Cung giảm)
    "surge": 1.5,
    "shortage": 1.8,
    "shutdown": 1.6,
    "maintenance": 0.8,
    "strike": 1.0,
    "tightness": 1.2,
    "bullish": 1.7,
    "increase": 0.7,
    "growth": 0.9,
    "expansion": 1.0,
    "recovery": 0.8,
    "disruption": 1.4,
    "force majeure": 1.9,
    "tariffs": 1.0,
    "anti-dumping": 1.2,
    "ban": 1.1,
    "cut": 0.9,
    "curtail": 0.8,
    "outage": 1.5,
    "explosion": 1.8,
    "fire": 1.6,
    "blockade": 1.4,
    "unrest": 1.0,
    "sanction": 1.2,
    "escalate": 0.8,

    # Tiêu cực (Bearish / Cầu giảm / Cung tăng)
    "bearish": -1.7,
    "oversupply": -1.8,
    "decline": -0.8,
    "decrease": -0.7,
    "drop": -0.9,
    "fall": -0.8,
    "plunge": -1.6,
    "crash": -1.8,
    "glut": -1.7,
    "slowdown": -1.0,
    "recession": -1.4,
    "weakness": -0.9,
    "soften": -0.7,
    "surplus": -1.5,
    "overcapacity": -1.6,
    "cutback": -0.8,
    "downturn": -1.1,
    "slump": -1.3,
    "easing": -0.6,
    "relaxation": -0.5,
    
    # Từ khóa tiếng Việt tương đương
    "thiếu hụt": 1.8,
    "tăng mạnh": 1.5,
    "ngừng hoạt động": 1.6,
    "bảo dưỡng": 0.8,
    "đình công": 1.0,
    "khan hiếm": 1.5,
    "bất khả kháng": 1.9,
    "thuế chống bán phá giá": 1.2,
    "áp thuế": 1.0,
    "cấm vận": 1.2,
    "sự cố": 1.2,
    "cháy nổ": 1.6,
    "cắt giảm": 0.9,
    
    "dư thừa": -1.8,
    "sụt giảm": -0.9,
    "giảm mạnh": -1.5,
    "suy thoái": -1.4,
    "dư cung": -1.7,
    "hạ nhiệt": -0.8,
    "nới lỏng": -0.6,
}

def analyze_sentiment_quantitative(title: str, description: str) -> dict:
    """
    Phân tích sentiment định lượng sử dụng VADER (nếu có) kết hợp từ điển tài chính tùy chỉnh.
    Hoạt động offline hoàn toàn, deterministic 100%.
    """
    full_text = f"{title} {description}".lower()
    
    # 1. Thử dùng NLTK VADER nếu có sẵn và đã được download
    vader_scores = None
    try:
        from nltk.sentiment.vader import SentimentIntensityAnalyzer
        import nltk
        try:
            # Kiểm tra xem lexicon đã được tải chưa
            nltk.data.find('sentiment/vader_lexicon.zip')
        except LookupError:
            logger.info("[SentimentEngine] VADER lexicon not found. Downloading...")
            nltk.download('vader_lexicon', quiet=True)
            
        sia = SentimentIntensityAnalyzer()
        # Thêm từ điển tài chính của chúng ta vào VADER để tăng cường độ chính xác cho domain petrochemical
        sia.lexicon.update(FINANCIAL_LEXICON)
        vader_scores = sia.polarity_scores(full_text)
    except Exception as e:
        logger.debug(f"[SentimentEngine] VADER initialization failed: {e}. Using rule-based fallback.")

    # 2. Thuật toán Rule-based custom Lexicon Analyzer (Fallback & bổ trợ)
    lexicon_score = 0.0
    matched_words = []
    
    # Tìm kiếm các từ khóa có trong từ điển
    # Dùng regex để khớp toàn bộ từ (word boundary)
    for word, weight in FINANCIAL_LEXICON.items():
        pattern = r'\b' + re.escape(word) + r'\b'
        matches = re.findall(pattern, full_text)
        if matches:
            lexicon_score += weight * len(matches)
            matched_words.append((word, weight, len(matches)))

    # Phân loại độ mạnh yếu (severity) dựa trên tổng số từ khóa khớp và trọng số
    severity = 0.5
    confidence = 0.8
    
    if matched_words:
        abs_score = abs(lexicon_score)
        if abs_score > 3.0:
            severity = 0.9
            confidence = 0.9
        elif abs_score > 1.5:
            severity = 0.7
            confidence = 0.85
        elif abs_score > 0.5:
            severity = 0.5
            confidence = 0.8
        else:
            severity = 0.3
            confidence = 0.7
    else:
        severity = 0.3
        confidence = 0.65

    # 3. Kết hợp kết quả (VADER + Custom Lexicon)
    if vader_scores:
        compound = vader_scores['compound']
        # VADER compound score nằm trong khoảng [-1.0, 1.0]
        if compound >= 0.05:
            direction = "bullish_price"
            score = compound
        elif compound <= -0.05:
            direction = "bearish_price"
            score = compound
        else:
            direction = "neutral"
            score = compound
    else:
        # Dùng kết quả custom lexicon làm chính
        if lexicon_score > 0.2:
            direction = "bullish_price"
            score = min(1.0, lexicon_score / 3.0)
        elif lexicon_score < -0.2:
            direction = "bearish_price"
            score = max(-1.0, lexicon_score / 3.0)
        else:
            direction = "neutral"
            score = 0.0

    return {
        "direction": direction,
        "score": round(float(score), 4),
        "severity": severity,
        "confidence": confidence,
        "matched_keywords": [w[0] for w in matched_words],
        "method": "vader_lexicon" if vader_scores else "custom_financial_lexicon"
    }
