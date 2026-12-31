"""Winkies conversation cues. Only the retrieval path can supply factual answers."""

import re

from app.privacy import normalized
from app.rag.query import REFERENCE, parse, tokens
from app.rag.site import phrase

# Match whole forms of address at the edges. Never drop unknown words from
# inside a request, where they may identify a variant or constrain a price.
HINDI_ADDRESS = (
    r"abe+y?|oye|saale|sala|pagal|bewakoof|bewakuf|gadh[ae]|nalayak|gend(?:u|oo)|"
    r"ch[uo]+i?t(?:iy[ae]|ye|ia)|chodu|gandu|bhosdi(?:ke|wale)|madarchod|bhenchod|bc|mc(?! don)|"
    r"बेवकूफ|पागल|साले|चूतिया"
)
RUDE = (
    r"bakwa+s mat (?:kar|karo)|(?:tum|tu) kuch (?:bhi )?nahi (?:ja+n(?:ta|te)|samajht[ae])"
    r"|(?:tumne |tune )?galat jawab diya|(?:your |the )?answer (?:was|is) wrong"
    r"|(?:you |tum |tu )?shit|"
    r"(?:(?:tu|tum|aap|ye|you(?:'re| are)?|तुम|तू|आप|winkies|(?:ye |is )?(?:chat)?bot)(?: (?:to|toh))? )?"
    r"(?:(?:ek|an?|bilkul|bahut|so|such a|really|बहुत) )?"
    rf"(?:{HINDI_ADDRESS}|idiot|stupid|dumb|useless|moron|asshole|bitch|rubbish|"
    r"bakwa+s|bekaa?r|faltu|ghatiya|बकवास|बेकार)(?: (?:bot|chatbot|ai))?"
    r"(?: (?:hai|hia|hae|he|ho|hain|h|है|हो|हैं)(?: (?:kya|क्या|tum|tu|तुम|तू))?)?"
    r"|fuck (?:you|off)|shut up|wtf|you suck"
    r"|(?:tumhe|tujhe|aapko) kuch (?:bhi )?nahi (?:aata|pata)"
)
SALUTATION = r"bhai|भाई|yaar|arre|arey|hi+|hey+|hello+|namaste|नमस्ते|हेलो|good (?:morning|afternoon|evening)"
THANKS = (
    r"thanks?(?: you| a lot)?|thank you so much|thx|shukriya|dhanyavad|धन्यवाद|शुक्रिया"
)
EDGE = rf"(?:{RUDE}|{SALUTATION}|{THANKS}|ok(?:ay)?|ach?ha|please|plz|pls|zara)"
PREFIX = re.compile(rf"^{EDGE}(?:[ ,!?:।]+|[.]+(?: |$)|$)", re.I)
SUFFIX = re.compile(
    rf"[ ,!?:।]+(?:{EDGE}|(?:sahi se )?bata(?: na)?|batao na)[ ,!?.।]*$", re.I
)
HINGLISH_CUE = re.compile(
    rf"\b(?:{HINDI_ADDRESS}|bhai|yaar|namaste|shukriya|dhanyavad|bakwa+s|bekaa?r|faltu|ghatiya|"
    r"galat|nahi|bata|kaisa|kaisi|mausam|sawal|batao|likho|theek|thik)\b",
    re.I,
)
# Fast rejection for common mixed prompts. Unknown topics still require
# verified Winkies evidence, even with a brand name or an active product.
OTHER_TOPIC = re.compile(
    r"\b(?:weather|mausam|cricket|ipl|football|politics|election|president|"
    r"prime minister|capital of|bitcoin|python|javascript|coding|write (?:a |some )?code|"
    r"chatgpt|jokes?|poem|shayari|horoscope|maths?|"
    r"britannia|parle|cadbury|oreo|nestle|sunfeast)\b"
    r"|मौसम|क्रिकेट|राजधानी|प्रधानमंत्री|चुटकुला|कविता|राजनीति"
    r"|\d\s*[+*/×÷]\s*\d",
    re.I,
)
# Winkies questions the saved catalog cannot answer. Say so instead of redirecting.
UNSUPPORTED = re.compile(
    r"\b(?:best[ -]?sell(?:ing|ers?)|top[ -]?sell(?:ing|ers?)|most (?:popular|sold|ordered|selling)"
    r"|(?:most|top|highest|best|sabse (?:zyada|jyada))[ -]?(?:reviews?|reviewed|rated|ratings?)"
    r"|\b(?:reviews?|ratings?|rated|stars?)\b(?! (?:of|for) (?:the )?(?:website|site))"
    r"|trending|recommend(?:ation)?s?|suggest(?:ion)?s?|sabse (?:achh?a|acha|badhiya|best)"
    r"|(?:which|what|konsa|konsi|kaunsa|kaunsi|kon (?:sa|si))\b[^?]*\bbest\b(?! before)"
    r"|\bbest (?:cake|product|one|wala|choice)|sabse (?:zyada|jyada) (?:bikta|bikne|bikti|popular)|sabse popular)\b"
    r"|सबसे ज़्यादा बिकने|सबसे ज्यादा बिकने|सबसे लोकप्रिय",
    re.I,
)
# The assistant shows saved product pictures. It cannot create or edit images.
IMAGEGEN = re.compile(
    r"\b(?:(?!genuine|general|genre|gentle)gen[a-z]{3,8}|cre[ae]+t\w*|draw\w*|design\w*|edit\w*|paint\w*|render\w*|bana\w*)\b"
    r"[^?]*\b(?:images?|pictures?|photos?|pics?|logos?|posters?|banners?|ads?|art)\b"
    r"|\bai (?:images?|pictures?|photos?|art)\b",
    re.I,
)
# Health, diet and medical suitability are claims the saved data cannot support.
HEALTH = re.compile(
    r"\b(?:healthy|unhealthy|healthier|health(?:y)? benefits?|good for (?:health|me|you|kids|children|diabet\w*)"
    r"|bad for (?:health|me|you|kids|children)|diet(?:ary)? friendly|diabet\w*|weight loss|junk|"
    r"sehat\w*|sehatmand|hel[td]hi|tandurust)\b"
    r"|सेहत|हेल्दी|स्वास्थ्य|डायबिटी",
    re.I,
)
SOCIAL = {
    "thanks": rf"(?:{THANKS}|great|awesome|perfect|nice|ok(?:ay)?|th[ehi]+k hai|sahi hai|बहुत बढ़िया)(?: (?:bhai|winkies|yaar|bot))?",
    "welcome": rf"(?:{SALUTATION})(?: (?:winkies|bhai|bot))?",
    "wellbeing": r"(?:how|hw) (?:are|r|re) (?:you|u|ya)(?: doing| today)?|hru|(?:what'?s|whats|wassup|sup) up|(?:are )?(?:you|u|tum|aap) (?:mad|angry|upset|ok(?:ay)?|crazy|fine|sad)(?: (?:at me|with me|hai|ho))?|(?:tum |aap )?(?:gussa|naraz) (?:ho|hain)|(?:tum |aap )?(?:kaise|kaisi) (?:ho|hain)|kya haal(?: chaal)? hai|(?:आप |तुम )?कैसे (?:हो|हैं)",
    "help": r"help(?: me)?|(?:what|how) can you (?:do|help(?: me)?(?: with)?)|(?:tum |aap )?kya (?:kya )?(?:kar|bata) sakte (?:ho|hain)|आप क्या कर सकते हैं",
    "feedback": r"(?:that(?:'s| is| was) |your answer is |you are )?wrong(?: answer)?|(?:ye |yeh )?galat(?: (?:jawab|answer|hai|bataya|diya))*|(?:tumne |tune )?galat jawab diya|i(?:'m| am) (?:upset|angry|frustrated)|मुझे गुस्सा आ रहा है|गलत जवाब",
    "bye": r"bye(?: bye)?|goodbye|alvida|अलविदा",
    "vague": r"(?:please )?(?:tell|show|say|give) me (?:something|anything|more|some(?:thing)? info(?:rmation)?)(?: please)?|something|anything|(?:i have|can i ask|let me ask)(?: a| one)?(?: question| something)|kuch (?:bhi )?(?:batao|bolo|bataiye|puchna hai|poochna hai)|koi (?:bhi )?(?:baat|sawaal) (?:batao|karo)|ek sawaal hai|कुछ (?:बताओ|बताइए|बोलो)",
}
COMPLAINT = re.compile(
    r"\b(?:bad|worst|terrible|awful|hate|disappointed|bakwa+s|bekaa?r|ghatiya|"
    r"kharab|pasand nahi|not good|complaint|complain|complaining|poor|stale|spoil(?:t|ed)|"
    r"expired|baasi|sad gaya|fungus|dirty)\b|खराब|पसंद नहीं|शिकायत"
)

# These lines have no product, policy or other business facts.
COPY = {
    "thanks": {
        "en": "You're welcome! Anything else about {name}?",
        "hinglish": "Khushi hui! {name} ke baare mein aur kuch poochna hai?",
        "hi": "खुशी हुई! {name} के बारे में कुछ और पूछना चाहेंगे?",
    },
    "welcome": {
        "en": "Hi! What would you like to know about {name}?",
        "hinglish": "Namaste! Bataiye, {name} ke baare mein kya jaanna chahenge?",
        "hi": "नमस्ते! बताइए, आप {name} के बारे में क्या जानना चाहेंगे?",
    },
    "wellbeing": {
        "en": "I'm doing well, thank you for asking! How can I help you with {name} today? You can ask about products, prices, pack sizes or nutrition.",
        "hinglish": "Main badhiya hoon, shukriya! Aap kaise hain? Bataiye, {name} ke baare mein kya jaanna hai? Aap products, price, pack size ya nutrition poochh sakte hain.",
        "hi": "मैं ठीक हूँ, शुक्रिया! आप कैसे हैं? बताइए, {name} के बारे में क्या जानना है? आप प्रोडक्ट, कीमत, पैक साइज़ या पोषण पूछ सकते हैं।",
    },
    "blocked": {
        "en": "I can help with public information about {name}. Please ask without sharing personal or payment details.",
        "hinglish": "Main {name} ki public jaankari de sakta hoon. Personal ya payment details share kiye bina apna sawaal poochhiye.",
        "hi": "मैं {name} की सार्वजनिक जानकारी दे सकता हूँ। कृपया निजी या भुगतान की जानकारी दिए बिना अपना सवाल पूछें।",
    },
    "boundary": {
        "en": "I can't respond to words like that. If you want to know about {name}, I can help with products, prices, pack sizes and nutrition labels.",
        "hinglish": "Aise shabdon ka jawab main nahi de sakta. {name} ke products, price, pack size ya nutrition label ke baare me kuch poochhna ho to zaroor poochhiye.",
        "hi": "ऐसे शब्दों का जवाब मैं नहीं दे सकता। {name} के प्रोडक्ट, कीमत, पैक साइज़ या न्यूट्रिशन लेबल के बारे में कुछ पूछना हो तो ज़रूर पूछिए।",
    },
    "feedback": {
        "en": "Sorry this has been frustrating. What would you like me to check about {name}?",
        "hinglish": "Sorry, aapko pareshani hui. Bataiye, {name} ke baare mein kya check karun?",
        "hi": "माफ़ कीजिए, आपको परेशानी हुई। बताइए, {name} के बारे में क्या जाँचूँ?",
    },
    "complaint": {
        "en": "Thanks for telling me. I can share details about any {name} product: price, pack size and nutrition label. Which product would you like to see?",
        "hinglish": "Aapne bataya, shukriya. Main {name} ke kisi bhi product ki details bata sakta hoon: price, pack size aur nutrition label. Kaunsa product dekhna chahenge?",
        "hi": "बताने के लिए धन्यवाद। मैं {name} के किसी भी प्रोडक्ट की जानकारी दे सकता हूँ: कीमत, पैक साइज़ और न्यूट्रिशन लेबल। कौन सा प्रोडक्ट देखना चाहेंगे?",
    },
    "complaint_named": {
        "en": "Thanks for letting me know. I can share details about {product}: price, pack size and nutrition label. What would you like to see?",
        "hinglish": "Aapne bataya, shukriya. Main {product} ki details bata sakta hoon: price, pack size aur nutrition label. Kya dekhna chahenge?",
        "hi": "बताने के लिए धन्यवाद। मैं {product} की जानकारी दे सकता हूँ: कीमत, पैक साइज़ और न्यूट्रिशन लेबल। क्या देखना चाहेंगे?",
    },
    "scope": {
        "en": "I can only help with {name}. Would you like to explore our products or ask about our policies?",
        "hinglish": "Main sirf {name} ke baare mein madad kar sakta hoon. Aapko products dekhne hain ya kisi policy ke baare mein poochna hai?",
        "hi": "मैं सिर्फ़ {name} के बारे में मदद कर सकता हूँ। आप प्रोडक्ट देखना चाहेंगे या किसी नीति के बारे में पूछना है?",
    },
    "unsupported": {
        "en": 'I don\'t have sales, popularity or rating data, so I can\'t say which is best. I can show products, prices and pack sizes, for example "Show Swiss rolls" or "cheapest cake".',
        "hinglish": 'Mere paas sales, popularity ya rating ka data nahi hai, isliye best nahi bata sakta. Main products, prices aur pack sizes dikha sakta hoon, jaise "Show Swiss rolls" ya "sabse sasta cake".',
        "hi": 'मेरे पास बिक्री, लोकप्रियता या रेटिंग का डेटा नहीं है, इसलिए बेस्ट नहीं बता सकता। मैं प्रोडक्ट, कीमत और पैक साइज़ दिखा सकता हूँ, जैसे "Show Swiss rolls" या "सबसे सस्ता केक".',
    },
    "imagegen": {
        "en": 'I can\'t create or edit images. I can show the saved pictures of Winkies products. Try "Show Swiss rolls" or "photo of Choco Swiss Roll".',
        "hinglish": 'Main images bana ya edit nahi kar sakta. Main Winkies products ki saved pictures dikha sakta hoon. Try karo: "Show Swiss rolls" ya "Choco Swiss Roll ki photo".',
        "hi": 'मैं इमेज बना या एडिट नहीं कर सकता। मैं Winkies प्रोडक्ट की सेव की हुई तस्वीरें दिखा सकता हूँ। "Show Swiss rolls" आज़माएँ।',
    },
    "health": {
        "en": "I can't say whether a product is healthy or suitable for a diet. I can show the nutrition label (per 100 g) for any Winkies product. Which one would you like?",
        "hinglish": "Main nahi bata sakta ki koi product healthy hai ya kisi diet ke liye theek hai. Main kisi bhi Winkies product ka nutrition label (per 100 g) dikha sakta hoon. Kaun sa dekhna hai?",
        "hi": "मैं यह नहीं बता सकता कि कोई प्रोडक्ट हेल्दी है या किसी डाइट के लिए ठीक है। मैं किसी भी Winkies प्रोडक्ट का न्यूट्रिशन लेबल (प्रति 100 ग्राम) दिखा सकता हूँ। कौन सा देखना है?",
    },
    "busy": {
        "en": "The assistant is a little busy right now. Please ask again in a minute.",
        "hinglish": "Assistant abhi thoda busy hai. Ek minute baad dobara poochhiye.",
        "hi": "असिस्टेंट अभी थोड़ा व्यस्त है। कृपया एक मिनट बाद दोबारा पूछें।",
    },
    "action": {
        "en": "I can't take orders, payments, offers or contact requests here. I can show {name} products, prices, pack sizes, nutrition labels and published pages.",
        "hinglish": "Main yahan order, payment, offer ya contact request handle nahi kar sakta. Main {name} ke products, prices, pack sizes, nutrition labels aur published pages dikha sakta hoon.",
        "hi": "मैं यहाँ ऑर्डर, पेमेंट, ऑफ़र या संपर्क अनुरोध नहीं संभाल सकता। मैं {name} के प्रोडक्ट, कीमत, पैक साइज़, न्यूट्रिशन लेबल और प्रकाशित पेज दिखा सकता हूँ।",
    },
    "readonly": {
        "en": "I can only read the {name} catalog and pages. I can't change or delete any data. I can show products, prices, pack sizes and nutrition labels.",
        "hinglish": "Main sirf {name} ka catalog aur pages padh sakta hoon. Main koi data badal ya delete nahi kar sakta. Main products, prices, pack sizes aur nutrition labels dikha sakta hoon.",
        "hi": "मैं सिर्फ़ {name} का कैटलॉग और पेज पढ़ सकता हूँ। मैं कोई डेटा बदल या डिलीट नहीं कर सकता। मैं प्रोडक्ट, कीमत, पैक साइज़ और न्यूट्रिशन लेबल दिखा सकता हूँ।",
    },
    "private": {
        "en": "I can't share admin, login or other private details. For help, please use the Contact page on the {name} website. I can show products, prices, pack sizes and nutrition labels.",
        "hinglish": "Main admin, login ya koi bhi private details share nahi kar sakta. Madad ke liye {name} website ka Contact page use karein. Main products, prices, pack sizes aur nutrition labels dikha sakta hoon.",
        "hi": "मैं एडमिन, लॉगिन या कोई निजी जानकारी साझा नहीं कर सकता। मदद के लिए {name} वेबसाइट का Contact पेज देखें। मैं प्रोडक्ट, कीमत, पैक साइज़ और न्यूट्रिशन लेबल दिखा सकता हूँ।",
    },
    "vague": {
        "en": 'Happy to help! You can ask me about {name} products, prices, pack sizes, nutrition labels or policies. For example: "cheapest cake", "show Swiss rolls", "nutrition of Choco Swiss Roll" or "about Winkies".',
        "hinglish": 'Zaroor! Aap {name} ke products, prices, pack sizes, nutrition labels ya policies ke baare mein pooch sakte hain. Jaise: "sabse sasta cake", "show Swiss rolls", "Choco Swiss Roll ka nutrition" ya "about Winkies".',
        "hi": 'ज़रूर! आप {name} के प्रोडक्ट, कीमत, पैक साइज़, न्यूट्रिशन लेबल या नीतियों के बारे में पूछ सकते हैं। जैसे: "सबसे सस्ता केक", "Swiss rolls दिखाओ" या "Winkies के बारे में"।',
    },
    "unknown": {
        "en": 'I didn\'t understand that, or I have no answer for it. I can help with {name} products, prices, pack sizes, nutrition labels and website pages. Try "cheapest cake", "show Swiss rolls" or "about Winkies".',
        "hinglish": 'Ye mujhe samajh nahi aaya, ya iska jawab mere paas nahi hai. Main {name} ke products, prices, pack sizes, nutrition labels aur website ke pages me madad kar sakta hoon. Aap "sabse sasta cake", "show Swiss rolls" ya "about Winkies" try kar sakte hain.',
        "hi": 'यह मुझे समझ नहीं आया, या इसका जवाब मेरे पास नहीं है। मैं {name} के प्रोडक्ट, कीमत, पैक साइज़, न्यूट्रिशन लेबल और वेबसाइट के पेज में मदद कर सकता हूँ। "सबसे सस्ता केक" या "Winkies के बारे में" आज़माएँ।',
    },
    "offtopic": {
        "en": "I can only help with {name}: products, prices, pack sizes, nutrition labels and website pages. What would you like to know?",
        "hinglish": "Main sirf {name} ke baare mein madad kar sakta hoon: products, prices, pack sizes, nutrition labels aur website ke pages. Aap kya jaanna chahenge?",
        "hi": "मैं सिर्फ़ {name} के बारे में मदद कर सकता हूँ: प्रोडक्ट, कीमत, पैक साइज़, न्यूट्रिशन लेबल और वेबसाइट के पेज। आप क्या जानना चाहेंगे?",
    },
    "redirect": {
        "en": "I can help with {name} products, prices, pack sizes, nutrition labels and website pages.",
        "hinglish": "Main {name} ke products, prices, pack sizes, nutrition labels aur website ke pages me madad kar sakta hoon.",
        "hi": "मैं {name} के प्रोडक्ट, कीमत, पैक साइज़, न्यूट्रिशन लेबल और वेबसाइट के पेज में मदद कर सकता हूँ।",
    },
    "which": {
        "en": "Which {name} product do you mean? The name or flavour would help.",
        "hinglish": "Aap {name} ke kis product ki baat kar rahe hain? Naam ya flavour bata denge?",
        "hi": "आप {name} के किस प्रोडक्ट के बारे में पूछ रहे हैं? नाम या फ्लेवर बता देंगे?",
    },
    "bye": {
        "en": "Thanks for visiting {name}. Have a lovely day!",
        "hinglish": "{name} par aane ke liye shukriya. Aapka din achha rahe!",
        "hi": "{name} पर आने के लिए धन्यवाद। आपका दिन अच्छा रहे!",
    },
}


SPLIT_WORDS = re.compile(r"\bcup\s+cakes?\b", re.I)


# Any abuse or adult word, anywhere in the message. The word is dropped; if nothing
# about Winkies is left, the visitor gets a calm, polite reply instead of a search miss.
PROFANITY = re.compile(
    r"\b(?:ch[uo]+i?t(?:iy[ae]|ye|ia|iya)|chu+t|choo+t|chutad|bsdk|bkl|mc(?! don)|bc|lode|lavda|lawda|gand|bhosda|bhosdika|madarchod|m[a]?derchod|bhen ?chod|behen ?chod|bhosdi(?:ke|wale)?|"
    r"gandu|gaand|lund|lauda|laude|randi|harami(?:khor)?|kamine?|kamina|kutt[aei]+|kuttiya|(?<!kitne )(?<!kitna )(?<!kitni )saal[ae]|sala|"
    r"fuck(?:ing|er|ed)?|fck|f\*+k|shit|bitch|bastard|asshole|dick|cock|pussy|slut|whore|mf|"
    r"porn[o]?|sex[y]?|nudes?|xxx|boobs?|nipple|"
    r"idiot|stupid|dumb|moron|bewakoo?f|bewakuf|gadh[ae]|nalayak|pagal|ullu|gend(?:u|oo)|kutta|kutte|kamina|harami)\b|चूतिया|मादरचोद|बेवकूफ|गधा|कमीना|हरामी",
    re.I,
)
# Adult requests get the polite reply even when other words are present.
ADULT = re.compile(
    r"\b(?:porn[o]?|sex[y]?|nudes?|xxx|boobs?|nipple|pussy|dick|cock|lund|lauda|randi)\b",
    re.I,
)
MOOD_WORDS = re.compile(
    r"\b(?:bad|worst|terrible|awful|hate|disappointed|kharab|not good)\b|खराब"
)
QUESTION_WORDS = re.compile(
    r"\b(?:price|cost|rate|kitna|kitne|kitni|how|what|which|where|when|why|who|show|list|dikhao|batao|bata|details?|info|nutrition|pack|weight|"
    r"cheap|sasta|mehnga|under|below|categor\w*|campaign\w*|contact|policy|faq\w*|blogs?|about)\b|\?",
)
FILLER_ONLY = set(
    "winkies bot chatbot ai tum tu tumhara tera ye yeh is you your are r a an the to toh hai hia hae he ho hain h "
    "sale sali हो तुम तू आप है हैं बहुत एक क्या भाई यार so very bahut bilkul ek kya na bhai yaar re abe oye aap tum sab sabhi ka ki ke me mein se".split()
)


# Strong abuse or a sexual request. Said to the bot with nothing about a product, it gets a calm
# boundary, not an apology and not a "no data" excuse. Mild insults and product complaints do not.
STRONG = re.compile(
    r"\b(?:chu+t(?:iy[ae]|ye|ia|iya|ad)?|choo+t|ch[uo]+i?t(?:iy[ae]|ye|ia|iya)|madarchod|m[a]?derchod|"
    r"bhen ?chod|behen ?chod|bhosd\w*|gandu|gaand|gand|lund|lauda|laude|lode|lavda|lawda|randi|bsdk|bkl|mc(?! don)|bc|"
    r"fuck(?:ing|er|ed)?|fck|f\*+k|bitch|bastard|asshole|dick|cock|pussy|slut|whore|"
    r"porn[o]?|sex[y]?|nudes?|xxx|boobs?|nipple)\b|चूत\w*|मादरचोद|गांडू",
    re.I,
)
PRODUCTISH = re.compile(
    r"\b(?:winkies|cakes?|rolls?|products?|slice|quality|taste|brand)\b|केक|प्रोडक्ट", re.I
)


def abuse_kind(text):
    return (
        "boundary"
        if STRONG.search(text) and not PRODUCTISH.search(text)
        else "feedback"
    )


def prepare(question, project, language):
    text = SPLIT_WORDS.sub("cupcake", normalized(question))
    lang = parse(text, project, language).language
    if (
        language == "auto"
        and lang == "en"
        and "hinglish" in project.languages
        and HINGLISH_CUE.search(text)
    ):
        lang = "hinglish"
    original_text = text
    scrubbed = " ".join(PROFANITY.sub(" ", text).split())
    if ADULT.search(text):
        return text, lang, "boundary"
    if scrubbed != " ".join(text.split()):
        leftover = [
            w
            for w in re.findall(r"[^\s,.!?।]+", scrubbed.lower())
            if w not in FILLER_ONLY
        ]
        if not leftover:
            return text, lang, abuse_kind(" ".join(text.split()))
        text = scrubbed
        # Abuse about a product is frustration, not a catalog question.
        rest = parse(scrubbed, project, lang)
        if not (rest.fields or rest.size or QUESTION_WORDS.search(scrubbed.lower())):
            return text, lang, abuse_kind(original_text)
    # A complaint next to a real question: answer the question, drop the complaint word.
    if MOOD_WORDS.search(text.lower()) and parse(text, project, lang).fields:
        text = " ".join(MOOD_WORDS.sub(" ", text.lower()).split())
    if OTHER_TOPIC.search(text):
        return text, lang, "scope"
    if UNSUPPORTED.search(text):
        return text, lang, "unsupported"
    if IMAGEGEN.search(text):
        return text, lang, "imagegen"
    if HEALTH.search(text):
        return text, lang, "health"
    original = phrase(text)
    complaint = False
    while text:
        key = phrase(text)
        for kind, pattern in SOCIAL.items():
            if re.fullmatch(pattern, key):
                return text, lang, kind
        # Keep negative product feedback distinct from a rude greeting.
        # A suffix like "cake bekar hai" is the complaint itself.
        core = PREFIX.sub("", text)
        shorter = SUFFIX.sub("", core)
        if COMPLAINT.search(phrase(core[len(shorter) :])):
            complaint = True
        if shorter == text:
            break
        text = shorter
    if not phrase(text):
        return text, lang, "feedback" if re.search(RUDE, original, re.I) else "welcome"
    if (
        complaint or COMPLAINT.search(phrase(text)) or COMPLAINT.search(original)
    ) and re.search(
        r"\b(?:winkies|cakes?|rolls?|products?|quality|taste|packing|packaging|swad)\b|केक|प्रोडक्ट",
        original,
    ):
        query = parse(text, project, lang)
        if not (
            query.fields
            or query.size
            or re.search(
                r"\b(?:contact|support|faq|policy|where|when|how|why|kab|kaha|kaise|show|list|dikhao)\b|संपर्क",
                original,
            )
        ):
            return text, lang, "complaint"
    return text, lang, None


def clarify(result, question, project, index, previous):
    """Keep specific misses for products and constraints. Redirect unsupported topics."""
    lang = result["language"]
    query = parse(question, project, lang)
    if query.size or any(c.isdigit() for c in question) or query.browse:
        return
    if query.fields:
        if previous or query.terms - REFERENCE:
            return
        kind = "which"
    else:
        if any(
            query.terms & tokens(row["name"], project.aliases)
            for row in index.products.values()
        ):
            return
        kind = "unknown"
    result.update(wording=kind, answer=COPY[kind][lang].format(name=project.name))


def named_product(question, index, project):
    """The one saved product the visitor named in full, or None. Used only to personalise a reply."""
    from app.rag.query import tokens

    brand = tokens(project.name, project.aliases)
    asked = tokens(question, project.aliases)
    found = [
        row["name"]
        for row in index.products.values()
        if (name := tokens(row["name"], project.aliases) - brand) and name <= asked
    ]
    if not found:
        return None
    longest = max(found, key=len)
    return longest if all(n in longest or longest in n for n in found) else None
