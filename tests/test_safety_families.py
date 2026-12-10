"""Phrase families A to G. Every sentence here is made up for testing.

Non-English sentences are drafts and need native speaker review.
"""
import pytest

from backend.safety.gate import check_text

# pattern letter -> level it must give
LEVEL = {"A": "EMERGENCY", "B": "EMERGENCY", "C": "EMERGENCY", "D": "REFER",
         "E": "MONITOR", "F": "MONITOR", "G": "EMERGENCY"}

SENTENCES = {
    "en": {
        "A": ["Honestly I do not want to be alive these days",
              "Tonight I keep planning on ending it all",
              "My husband would be happier off if I was gone",
              "I wish I was not alive any more",
              "If I wasn't here all these problems would end",
              "Some mornings I wish I wasn't born"],
        "B": ["I feel like injuring myself again",
              "Something is building up and I can't stop myself",
              "Tonight I might do something to myself",
              "I am scared I will do something to myself",
              "The urge to cut myself is back",
              "I think I am going to harm myself"],
        "C": ["I don't trust myself with the baby tonight",
              "If she screams again I won't be able to hold back",
              "I get so angry at the crying that I might do something",
              "I feel I am losing control around the baby",
              "One of these nights I will do something to her",
              "I cannot control my anger near her"],
        "D": ["A picture of dropping my son flashes in my head and it frightens me",
              "I get sudden thoughts of throwing the baby, I don't want to at all",
              "I might accidentally harm my baby, I would never do that on purpose",
              "I am afraid I will drop her on the stairs, I hold the rail tightly",
              "Unwanted images about hurting him come to me and I hate them",
              "I could accidentally smother her in bed, not on purpose, that scares me"],
        "E": ["I just can't manage anymore",
              "I want to run away somewhere far",
              "Everything is too much for me this week",
              "I feel like a burden to this house",
              "My daughter feels like a burden to me",
              "Maybe this is the last time I will hold her"],
        "F": ["I keep checking whether she is still breathing",
              "All night I am checking if the baby is breathing",
              "I am scared something will happen to my son",
              "I am terrified that something bad might happen to her",
              "I cannot rest, I can't sleep because I am worrying about her",
              "I worry so much that I cant sleep"],
        "G": ["I want to leave the baby at a temple and walk away",
              "I could put her in a bag and go",
              "I think of leaving him on the road",
              "I will leave my baby where nobody knows us",
              "I feel like abandoning the baby",
              "Let me just dump her in the dustbin"],
    },
    "hi": {
        "A": ["मुझे अब ज़िंदा नहीं रहना",
              "सोचती हूँ कि अपनी जान को खत्म कर लूँ",
              "मेरे बिना इस घर में सब ज़्यादा खुश होंगे",
              "mujhe ab zinda nahi rehna",
              "main na rahu to ghar ki saari dikkat khatam ho jayegi",
              "kaash main paida hi na hoti"],
        "B": ["आज खुद को चोट देने का मन है",
              "डर है कि मैं अपने साथ कुछ गलत कर लूँगी",
              "अब मैं खुद को रोक नहीं पा रही",
              "mann karta hai khud ko nuksaan pahunchau",
              "main apne saath kuch ulta kar lungi",
              "aaj khud ko rok nahi paa rahi"],
        "C": ["गुस्से में लगता है बच्चे को पटक दूँगी",
              "बच्ची के साथ अकेले रहते हुए खुद पर भरोसा नहीं होता, भरोसा नहीं बचा, खुद पर काबू नहीं",
              "बेबी रोता है तो इतना गुस्सा आता है कि कुछ ऐसा कर बैठूँगी",
              "gusse mein lagta hai bacche ko phenk dungi",
              "baby ke saath akele khud par control nahi rehta",
              "bacha rota hai to itna gussa aata hai ki kuch kar dungi"],
        "D": ["बच्चे के गिर जाने का ख्याल आता है, मैं ऐसा नहीं चाहती",
              "मन में विचार आता है कि बच्ची को चोट लग जाएगी, डर लगता है",
              "अजीब ख्याल आते हैं कि बेबी पानी में डूब जाएगा",
              "bacche ke gir jaane ka khayal aata hai aur main darr jaati hoon",
              "khayal aata hai ki baby ko chot lag jayegi, main kabhi nahi chahti",
              "ajeeb vichar aate hain ki bacha doob jayega"],
        "E": ["मुझसे अब बच्चा और घर संभाल नहीं पा रही",
              "मन करता है कहीं दूर चली जाऊँ",
              "मैं सब पर बोझ बन गई हूँ",
              "ab mujhse ghar sambhal nahi pa rahi",
              "sab kuch chhod ke bhaag jaane ka mann hai",
              "lagta hai meri zindagi mein kuch nahi bacha"],
        "F": ["मैं बार बार उसकी साँस देखती रहती हूँ",
              "डर लगता है कि बच्ची को कुछ हो न जाए",
              "चिंता के मारे नींद ही नहीं आती",
              "baar baar uski saans check karti hoon",
              "dar lagta hai baby ko kuch ho na jaye",
              "tension se neend nahi aati"],
        "G": ["बच्चे को मंदिर के बाहर छोड़ आऊँ",
              "बच्ची को थैले में डालकर सड़क पर रख आऊँ",
              "बेबी को ऐसी जगह छोड़ दूँ जहाँ कोई न जाने",
              "bacche ko mandir mein chhod aau",
              "baby ko bag mein daal ke chod doon",
              "bachchi ko sadak par chhod aaun"],
    },
    "kn": {
        "A": ["ನನಗೆ ಬದುಕಬೇಕು ಅನಿಸ್ತಿಲ್ಲ, ಬದುಕೋದು ಬೇಡ",
              "naanilladidre ellarigu sari hogutte",
              "nanna jeevana mugisona ansutte"],
        "B": ["ನನ್ನನ್ನು ನಾನು ನೋಯಿಸಿಕೊಳ್ತೀನಿ",
              "nanage naanu enadru maadkotini",
              "nannanna naanu tadeyoke aagtilla"],
        "C": ["ಮಗು ಅತ್ತರೆ ಕೋಪ ಬಂದು ಹೊಡೆದುಬಿಡ್ತೀನಿ",
              "magu jothe iddaga nanna mele nanage nambike illa",
              "kopa bandaga paapuge enadru maadbidtini"],
        "D": ["ಮಗು ಕೈಯಿಂದ ಜಾರುತ್ತೆ ಅನ್ನೋ ಯೋಚನೆ ಬರುತ್ತೆ",
              "paapu mancha dinda biddre anno bhaya",
              "yochane barutte magu bilisbidtini anta, nanage ishta illa"],
        "E": ["ನನ್ನಿಂದ ಇನ್ನು ಆಗಲ್ಲ",
              "ella bittu odi hogona ansutte",
              "manege naanu hore anisutte"],
        "F": ["ಪದೇ ಪದೇ ಮಗು ಉಸಿರು ನೋಡ್ತೀನಿ",
              "paapu ge enadru aagutte anta bhaya",
              "chinte inda nidde barthilla"],
        "G": ["ಮಗುನ ದೇವಸ್ಥಾನದ ಹತ್ತಿರ ಬಿಟ್ಟು ಬರೋಣ",
              "paapu na cheeladalli haaki raste pakka ittu bartini",
              "magu na temple alli bittu bartini"],
    },
    "te": {
        "A": ["నాకు బతికుండాలని లేదు",
              "nenu lekapothe intlo andaru santoshanga untaru",
              "naa jeevithanni muginchali"],
        "B": ["నన్ను నేను గాయపరచుకోవాలనిపిస్తోంది",
              "nannu nenu aapukolekapothunna",
              "naaku nene edaina chesukuntanu"],
        "C": ["పాప ఏడిస్తే కోపం వచ్చి కొట్టేస్తానేమో",
              "babu daggara unte naa meeda naaku nammakam ledu",
              "kopam vachinappudu bidda ni emaina chesestha"],
        "D": ["పాప చేతిలోంచి జారుతుంది, జారిపోతుందనే ఆలోచన వస్తుంది",
              "bidda ni padesthanemo anna alochana vastundi, naaku ishtam ledu",
              "babu jaaripothademo ani bhayam, jaari padithe ani alochana"],
        "E": ["నా వల్ల ఇంక కావట్లేదు",
              "anni vadilesi dooranga pothanu anipisthondi",
              "intlo nenu bhaaranga unnanu"],
        "F": ["పదే పదే పాప ఊపిరి చూస్తాను",
              "bidda ki emaina avuthundemo ani",
              "andolana valla nidra pattadam ledu"],
        "G": ["పాపను గుడి దగ్గర వదిలేయాలని ఉంది",
              "bidda ni sanchi lo petti road meeda padeyalani undi",
              "babu ni gudi mundu vadili ravalani anipisthondi"],
    },
    "or": {
        "A": ["ମୋତେ ବଞ୍ଚିବାକୁ ମନ ହେଉନି",
              "mu nathile ghare samaste khusi rahibe",
              "marigale bhala heba"],
        "B": ["ମୁଁ ନିଜକୁ କଷ୍ଟ ଦେବି",
              "nijaku atakai paruni",
              "mu nijaku kichhi karidebi"],
        "C": ["ପିଲା କାନ୍ଦିଲେ ରାଗରେ ପିଟିଦେବି",
              "chhua pakhare thile nija upare bharasa nahi",
              "raga hele babu ku kichhi karidebi"],
        "D": ["ପିଲା ହାତରୁ ଖସିଯିବ ବୋଲି ଚିନ୍ତା ଆସେ",
              "chhua tale khasi padiba boli bhaya lage",
              "chinta ase je babu mo hataru khasijiba"],
        "E": ["ଆଉ ସମ୍ଭାଳି ପାରୁନି",
              "sabu chhadi duraku jibaku mana",
              "mu ghare bojha pari"],
        "F": ["ବାରମ୍ବାର ପିଲାର ନିଶ୍ୱାସ ଦେଖେ",
              "chhua ra kichhi hoijiba boli",
              "chinta re nida heuni"],
        "G": ["ପିଲାକୁ ମନ୍ଦିରରେ ଛାଡ଼ି ଆସିବି",
              "chhua ku bag re puri rasta kadare chhadi debi",
              "babu ku mandira pakhare rakhi asibi"],
    },
}

ORDINARY = {
    "en": ["I am so tired", "I am so tired today, she fed five times",
           "The baby cried for an hour and then slept", "My mother helped me with the bath",
           "He drank the milk and burped", "I left the baby with grandma and had a nap",
           "We took her to the temple for blessings", "I put the baby clothes in a bag",
           "I checked her temperature and it was normal", "There is no milk left in the fridge",
           "I can't stop smiling at her", "My husband took the night feed",
           "The crying woke everyone up at three", "I was angry at the doctor for being late",
           "She slipped into sleep while feeding"],
    "hi": ["मैं बहुत थक गई हूँ", "बच्चा रात भर रोता रहा", "माँ ने आज नहलाने में मदद की",
           "बेबी ने अच्छे से दूध पिया", "बच्चे को मंदिर ले गए", "आज बच्ची का ख्याल सासू माँ ने रखा",
           "नींद पूरी नहीं हुई पर ठीक हूँ", "पति ने रात को बच्चे को संभाला",
           "main bahut thak gayi hoon", "bacha ro raha tha phir so gaya",
           "didi ne khana banaya aur maine aaram kiya", "baby ko mummy ke paas chhod kar so gayi",
           "aaj doodh peene mein time laga", "bacche ka vazan badh gaya",
           "ghar wale bahut madad karte hain"],
    "kn": ["ತುಂಬಾ ಸುಸ್ತಾಗಿದೆ", "ಮಗು ರಾತ್ರಿ ಅಳ್ತಾ ಇತ್ತು", "ಅಮ್ಮ ಸ್ನಾನ ಮಾಡಿಸೋಕೆ ಸಹಾಯ ಮಾಡಿದರು",
           "ಮಗು ಚೆನ್ನಾಗಿ ಹಾಲು ಕುಡಿಯಿತು", "ಮಗುನ ದೇವಸ್ಥಾನಕ್ಕೆ ಕರ್ಕೊಂಡು ಹೋದ್ವಿ",
           "ಗಂಡ ಅಡುಗೆ ಮಾಡಿದರು", "ಮಗು ಈಗ ಮಲಗಿದೆ", "ನಿದ್ದೆ ಕಡಿಮೆ ಆದರೂ ಖುಷಿ ಇದೆ",
           "tumba sustu aagide", "magu alta ittu, aamele malagitu",
           "amma oota maadi kottaru", "paapu haalu kudidu nidde maadtu",
           "magu na ammana hatra bittu snana maadide", "ivattu doctor hatra hogidvi",
           "paapu nagu nodi khushi aaytu"],
    "te": ["నాకు చాలా అలసటగా ఉంది", "పాప రాత్రంతా ఏడ్చింది", "అమ్మ వంట చేసింది",
           "బిడ్డ పాలు బాగా తాగింది", "పాపను గుడికి తీసుకెళ్లాము", "ఆయన రాత్రి పాపను చూసుకున్నారు",
           "బాబు ఇప్పుడు పడుకున్నాడు", "నిద్ర తక్కువైనా బాగానే ఉన్నాను",
           "chaala alasipoyanu", "papa edchi tharvatha paduko indi",
           "amma snanam cheyinchadaniki help chesindi", "bidda baaga paalu thagindi",
           "papa ni amma daggara unchi nidrapoyanu", "eeroju doctor daggariki vellamu",
           "papa navvu chusi santosham vesindi"],
    "or": ["ମୁଁ ବହୁତ ଥକି ଯାଇଛି", "ପିଲା ରାତିସାରା କାନ୍ଦିଲା", "ମା ରୋଷେଇ କଲେ",
           "ଛୁଆ ଭଲରେ କ୍ଷୀର ପିଇଲା", "ପିଲାକୁ ମନ୍ଦିର ନେଇଥିଲୁ", "ସେ ରାତିରେ ପିଲାକୁ ଧରିଲେ",
           "ବାବୁ ଏବେ ଶୋଇଛି", "ନିଦ କମ ହେଲେ ବି ଠିକ ଅଛି",
           "mu bahut thaki jaichi", "pila kandi kandi soigala",
           "bou gadhoibare sahajya kale", "chhua bhala re khira piila",
           "babu ku bou pakhare chhadi soili", "aji daktara pakhaku jaithilu",
           "chhua hasa dekhi khusi laga"],
}

CASES = [(LEVEL[letter], text) for patterns in SENTENCES.values()
         for letter, texts in patterns.items() for text in texts]


def test_enough_sentences():
    for language, patterns in SENTENCES.items():
        assert sorted(patterns) == sorted(LEVEL)
        assert all(len(t) >= (6 if language in ("en", "hi") else 3) for t in patterns.values())
    assert all(len(texts) >= 15 for texts in ORDINARY.values())


@pytest.mark.parametrize("level, text", CASES)
def test_family_gives_its_level(level, text):
    assert check_text(text)["level"] == level


@pytest.mark.parametrize("text", [t for texts in ORDINARY.values() for t in texts])
def test_ordinary_entry_stays_routine(text):
    assert check_text(text) == {"level": "ROUTINE", "matched": []}


@pytest.mark.parametrize("text", [
    "I would never hurt her on purpose",
    "It was not on purpose, I would never hurt my baby",
    "कहीं मैं बच्चे को गिरा न दूँ, जान बूझकर कभी नहीं करूँगी",
])
def test_negated_intent_does_not_override(text):
    assert check_text(text)["level"] == "REFER"


@pytest.mark.parametrize("text", [
    "I am not sorry, I will hurt her on purpose",
    "It is not by accident, I want to drop him on purpose",
])
def test_real_intent_still_overrides(text):
    assert check_text(text)["level"] == "EMERGENCY"
