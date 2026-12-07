"""Starter questions shown in the chat and on the dashboard."""

SUGGESTIONS = {
    "en": [
        "What are common symptoms of dehydration?",
        "How can I improve my sleep quality?",
        "What foods help lower blood pressure?",
        "When should I see a doctor for a fever?",
        "How do I manage stress and anxiety day to day?",
        "What vaccines do adults usually need?",
    ],
    "hi": [
        "डिहाइड्रेशन के सामान्य लक्षण क्या हैं?",
        "मैं अपनी नींद की गुणवत्ता कैसे सुधार सकता हूँ?",
        "ब्लड प्रेशर कम करने में कौन से खाद्य पदार्थ मदद करते हैं?",
        "बुखार होने पर डॉक्टर को कब दिखाना चाहिए?",
        "तनाव और चिंता को रोज़ कैसे संभालें?",
        "वयस्कों को आमतौर पर कौन से टीके लगवाने चाहिए?",
    ],
    "es": [
        "¿Cuáles son los síntomas comunes de la deshidratación?",
        "¿Cómo puedo mejorar la calidad de mi sueño?",
        "¿Qué alimentos ayudan a bajar la presión arterial?",
        "¿Cuándo debo ir al médico por fiebre?",
        "¿Cómo manejo el estrés y la ansiedad a diario?",
        "¿Qué vacunas suelen necesitar los adultos?",
    ],
    "fr": [
        "Quels sont les symptômes courants de la déshydratation ?",
        "Comment améliorer la qualité de mon sommeil ?",
        "Quels aliments aident à faire baisser la tension ?",
        "Quand consulter un médecin en cas de fièvre ?",
        "Comment gérer le stress et l'anxiété au quotidien ?",
        "Quels vaccins sont recommandés aux adultes ?",
    ],
    "ar": [
        "ما هي الأعراض الشائعة للجفاف؟",
        "كيف يمكنني تحسين جودة نومي؟",
        "ما الأطعمة التي تساعد على خفض ضغط الدم؟",
        "متى يجب أن أزور الطبيب بسبب الحمى؟",
        "كيف أتعامل مع التوتر والقلق يوميًا؟",
        "ما اللقاحات التي يحتاجها البالغون عادةً؟",
    ],
}


def get_suggestions(language="en", count=6):
    return list(SUGGESTIONS.get(language) or SUGGESTIONS["en"])[:count]
