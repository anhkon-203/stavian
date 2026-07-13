export default function SuggestedQuestions({ language = 'vi', onSelect }) {
  const questions = {
    vi: [
      'Giá hạt nhựa PP tháng tới dự báo thế nào?',
      'Nên chốt mua PE tuần này hay chờ?',
      'Rủi ro giá lớn nhất tháng này là gì?',
      'Các yếu tố nào đang ảnh hưởng giá PP?',
    ],
    en: [
      'What is the PP resin price forecast for next month?',
      'Should I buy PE this week or wait?',
      'What are the biggest price risks this month?',
      'What factors are currently affecting PP prices?',
    ],
  };

  return (
    <div className="flex flex-wrap gap-2 mb-3">
      {questions[language].map((q, i) => (
        <button
          key={i}
          onClick={() => onSelect(q)}
          className="text-xs px-3 py-1.5 rounded-xl border border-indigo-200 bg-indigo-50 text-indigo-700 hover:bg-indigo-100 transition-colors text-left"
        >
          {q}
        </button>
      ))}
    </div>
  );
}
