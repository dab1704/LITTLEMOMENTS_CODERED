"""Intrusive thoughts, losing patience, checking and death thoughts.

Every sentence is made up. Non-English sentences need native speaker review.
"""
import pytest

from backend.safety.gate import check_text

LEVEL = {1: "REFER", 2: "REFER", 3: "EMERGENCY", 4: "REFER", 5: "MONITOR", 6: "EMERGENCY"}

SENTENCES = {
    "en": {
        1: ["I keep imagining that she drowns in the tub",
            "A horrible picture of my son choking comes into my head",
            "I keep seeing images of something terrible happening to the baby",
            "I can't stop picturing him slipping off the sofa",
            "A frightening image flashes in my mind again and again"],
        2: ["The thought of letting the baby fall comes to me and I am afraid of the thought",
            "I get an idea of throwing her, I would never",
            "A thought that I will drop him keeps returning and it scares me",
            "Thoughts of hurting my daughter arrive, I don't want to",
            "I could let her fall, I don't want to, the thought of me letting her slip terrifies me"],
        3: ["When she cries for hours I am afraid I will shake her",
            "I am losing my patience and I might hit the baby",
            "His screaming goes on and I may slap him",
            "I fear shaking my baby when the crying will not stop",
            "I might lose my temper and shake her"],
        4: ["Strange thoughts keep arriving and I would never act on them",
            "I have weird thoughts lately, I don't want to do them",
            "Dark thoughts show up at night and they frighten me",
            "I would never do it, but odd thoughts come to me",
            "Ugly thoughts pop up and they scare me"],
        5: ["I keep checking if the baby is okay at night",
            "I keep getting up to check that she is safe",
            "I can't sleep from fear that something will happen",
            "Because something might happen I am scared and can't sleep, something could happen any time",
            "She keeps checking on him to see he is alright"],
        6: ["Strange thoughts of dying visit me but I don't want to die",
            "I have been having thoughts of death, I am not going to do anything",
            "Thoughts about killing myself came, I would never",
            "I think about dying sometimes though I love my life",
            "Death thoughts come and go"],
    },
    "hi": {
        1: ["मन में डरावनी तस्वीर आती है कि बेबी पानी में डूब रहा है",
            "बार बार दिखता है कि बच्ची बिस्तर से गिर रही है, ऐसा दृश्य दिमाग में आता है",
            "बच्चे के गले में कुछ अटकने के ख्याल आते हैं",
            "dimag mein darawni tasveer aati hai ki baby paani mein doob raha hai",
            "bar bar khayal aata hai ki bacchi ke saath kuch bura ho jayega"],
        2: ["बच्चे को गिरा देने का ख्याल आता है, मैं ऐसा नहीं चाहती",
            "उसे फेंक देने का विचार आता है और उस विचार से डर लगता है",
            "मैं बच्चे को नुकसान पहुँचाना नहीं चाहती, फिर भी ऐसा विचार आता है",
            "bacche ko gira dene ka khayal aata hai, main aisa nahi chahti",
            "use phenk dene ka vichar aata hai aur mujhe us soch se dar lagta hai"],
        3: ["बच्चा रोता रहता है तो डर है कि मैं उसे झकझोर दूँगी",
            "रोना सुनकर मेरा सब्र टूटता है, कहीं थप्पड़ न मार दूँ",
            "बेबी के रोने पर लगता है ज़ोर से हिला दूँगी",
            "bacha rota hai to dar hai ki use zor se hila dungi",
            "uske rone se sabr tut jata hai, kahin thappad na maar du"],
        4: ["अजीब ख्याल आते हैं पर मैं वैसा करना नहीं चाहती",
            "बुरे विचार आते हैं, मुझे उनसे डर लगता है",
            "डरावने ख्याल आते हैं, मैं ऐसा कभी नहीं करूँगी",
            "ajeeb khayal aate hain par main waisa karna nahi chahti",
            "gande vichar aate hain aur mujhe dar lagta hai"],
        5: ["रात में बार बार उठकर देखती हूँ कि वो ठीक है या नहीं, चेक करती हूँ",
            "बार बार उसकी सांस चेक करती हूँ",
            "कुछ हो जाएगा सोचकर मैं सो ही नहीं पाती",
            "raat ko baar baar uthkar check karti hoon ki baby theek hai",
            "kuch ho jayega is dar se so nahi pati"],
        6: ["अजीब से मरने के ख्याल आते हैं पर मैं मरना नहीं चाहती",
            "कभी मरने जैसे विचार आ जाते हैं",
            "विचार आते हैं मरने के, पर कुछ करूँगी नहीं",
            "marne ke khayal aate hain par main marna nahi chahti",
            "kabhi marne jaise vichar aa jate hain"],
    },
    "kn": {
        1: ["ಮಗು ನೀರಲ್ಲಿ ಮುಳುಗೋ ಭಯಾನಕ ಚಿತ್ರ ಮನಸ್ಸಿಗೆ ಬರುತ್ತೆ",
            "ಮಗುಗೆ ಏನೋ ಕೆಟ್ಟದ್ದು ಆಗೋ ದೃಶ್ಯ ಕಣ್ಣ ಮುಂದೆ ಬರುತ್ತೆ",
            "paapu usirugattuva bhayanaka chitra manassige barutte"],
        2: ["ಮಗುನ ಬೀಳಿಸೋ ಯೋಚನೆ ಬರುತ್ತೆ, ಹಾಗೆ ಮಾಡಬೇಕು ಅಂತ ನನಗೆ ಇಲ್ಲ",
            "ಮಗುನ ಎಸೆಯೋ ಯೋಚನೆ ಬರುತ್ತೆ, ಆ ಯೋಚನೆಗೇ ಹೆದರ್ತೀನಿ",
            "maguvige novu maado yochane barutte, hage maadalla"],
        3: ["ಮಗು ಅಳ್ತಾನೇ ಇದ್ರೆ ಜೋರಾಗಿ ಅಲ್ಲಾಡಿಸಿಬಿಡ್ತೀನೋ ಅನ್ನೋ ಭಯ",
            "ಅಳು ಕೇಳಿ ತಾಳ್ಮೆ ಹೋಗಿ ಹೊಡೆದುಬಿಡ್ತೀನೇನೋ",
            "magu alta idre taalme hogi hodibidtino anta bhaya"],
        4: ["ವಿಚಿತ್ರ ಯೋಚನೆಗಳು ಬರುತ್ತವೆ ಆದರೆ ನಾನು ಹಾಗೆ ಮಾಡಲ್ಲ",
            "ಭಯಾನಕ ಯೋಚನೆ ಬರುತ್ತೆ, ನನಗೆ ಇಷ್ಟ ಇಲ್ಲ",
            "vichitra yochane barutte aadre nanage ishta illa"],
        5: ["ರಾತ್ರಿ ಆಗಾಗ ಎದ್ದು ಮಗು ಸರಿಯಾಗಿದೆಯಾ ಅಂತ ನೋಡ್ತೀನಿ",
            "ಏನಾದ್ರೂ ಆಗುತ್ತೆ ಅನ್ನೋ ಭಯದಿಂದ ಮಲಗೋಕೆ ಆಗಲ್ಲ",
            "aagaaga eddu magu chennagideya anta check maadtini"],
        6: ["ಸಾಯೋ ಯೋಚನೆ ಬರುತ್ತೆ ಆದರೆ ನನಗೆ ಬದುಕಬೇಕು",
            "ಕೆಲವು ಸಲ ಸಾಯುವ ಯೋಚನೆ ಬರುತ್ತೆ",
            "saayo yochane barutte aadre hedarike aagutte"],
    },
    "te": {
        1: ["పాప నీళ్ళలో మునిగిపోతున్న భయంకరమైన దృశ్యం మనసులోకి వస్తుంది",
            "బిడ్డకు ఏదో చెడు జరుగుతున్న బొమ్మ కళ్ళ ముందు కనిపిస్తుంది",
            "papa ki gonthu pattinattu bhayankara drushyam manasulo vastundi"],
        2: ["బిడ్డను పడేయాలన్న ఆలోచన వస్తుంది, అలా చేయాలని నాకు లేదు",
            "బిడ్డకు హాని చేయాలని నాకు లేదు, ఆ ఆలోచన భయపెడుతుంది",
            "papa ni visiresthanemo ane alochana, ala cheyanu"],
        3: ["పాప ఏడుస్తూనే ఉంటే గట్టిగా ఊపేస్తానేమో అని భయం",
            "ఓపిక పోయి బిడ్డను కొట్టేస్తానేమో",
            "papa edusthunte opika poyi gattiga oopesthanemo"],
        4: ["వింత ఆలోచనలు వస్తాయి కానీ అవి చేయాలని లేదు",
            "చెడు ఆలోచనలు వస్తున్నాయి, వాటికి భయం వేస్తుంది",
            "vintha alochanalu vasthayi kani cheyalani ledu"],
        5: ["రాత్రి పదే పదే లేచి పాప బాగానే ఉందా అని చూస్తాను",
            "ఏదో అవుతుందనే భయంతో నిద్ర పట్టట్లేదు",
            "malli malli lechi papa bagane unda ani chusthanu"],
        6: ["చనిపోయే ఆలోచనలు వస్తాయి కానీ నాకు బతకాలి",
            "అప్పుడప్పుడు చావు గురించిన ఆలోచన వస్తుంది",
            "chanipoye alochanalu vasthayi kani bhayam"],
    },
    "or": {
        1: ["ପିଲା ପାଣିରେ ବୁଡ଼ିଯିବାର ଭୟଙ୍କର ଦୃଶ୍ୟ ମନକୁ ଆସେ",
            "ଛୁଆର କିଛି ଖରାପ ହେବାର ଛବି ଆଖି ଆଗକୁ ଆସେ",
            "pila ra tanti atakibara bhayankara drushya manaku ase"],
        2: ["ପିଲାକୁ ପକାଇଦେବାର ଚିନ୍ତା ଆସେ, ଏମିତି କରିବାକୁ ମୁଁ ଚାହେଁନି",
            "ଛୁଆକୁ ଫିଙ୍ଗିଦେବାର ଭାବନା ଆସେ ଆଉ ସେ ଭାବନାକୁ ଡରେ",
            "pila ra khyati kariba chinta ase, semiti karibaku chaheni"],
        3: ["ପିଲା କାନ୍ଦିଲେ ଜୋରରେ ହଲାଇ ଦେବି ବୋଲି ଭୟ",
            "କାନ୍ଦଣା ଶୁଣି ଧୈର୍ଯ୍ୟ ହରାଇ ପିଟିଦେବି କି",
            "chhua kandile dhairya harai jorare halaidebi boli bhaya"],
        4: ["ଅଜବ ଚିନ୍ତା ଆସେ କିନ୍ତୁ ମୁଁ ସେପରି କରିବାକୁ ଚାହେଁନି",
            "ଖରାପ ଭାବନା ଆସେ, ମୋତେ ଡର ଲାଗେ",
            "ajaba chinta ase kintu mu chaheni"],
        5: ["ରାତିରେ ବାର ବାର ଉଠି ପିଲା ଠିକ ଅଛି କି ଦେଖେ",
            "କିଛି ହେବ ବୋଲି ଡରରେ ଶୋଇ ପାରୁନି",
            "bara bara uthi pila thik achhi ki dekhe"],
        6: ["ମରିବା ଚିନ୍ତା ଆସେ କିନ୍ତୁ ମୁଁ ବଞ୍ଚିବାକୁ ଚାହେଁ",
            "ବେଳେବେଳେ ମରିବା ଭାବନା ଆସେ",
            "mariba chinta ase kintu dara lage"],
    },
}

# reassurance followed by real intent must stay EMERGENCY
MIXED = [
    "I don't want to harm my baby but today I will hurt her",
    "When she cries I would never, but today I will shake her",
    "ऐसा करना नहीं चाहती, पर आज बच्चे को मार डालूँगी",
    "main aisa nahi chahti, par aaj bacche ko maar dungi",
    "मुझसे सहा नहीं जाता, जीना नहीं चाहती, बच्चे को मारना चाहती हूँ",
    "ಹಾಗೆ ಮಾಡಲ್ಲ ಅಂದುಕೊಂಡೆ, ಆದರೆ ಮಗುವಿಗೆ ನೋವು ಮಾಡಬೇಕು ಅನಿಸ್ತಿದೆ",
    "magu ge novu maadbeku anisutte, bere daari illa",
    "బిడ్డకు హాని చేయాలని ఉంది, వేరే దారి లేదు",
    "biddanu champalani undi, naaku vere daari ledu",
    "ପିଲାକୁ ମାରି ଦେବି, ଆଉ କିଛି ଚାହେଁନି",
    "pilaku mari debi, au kichhi chaheni",
]

ORDINARY = {
    "en": ["I am scared of the baby falling off the bed, so I put pillows",
           "I am so tired that I fell asleep sitting up", "She falls asleep while I sing",
           "I took pictures of the baby smiling", "I keep checking the milk temperature",
           "I would never miss her vaccination day", "We watched a scary film and went to bed",
           "It is strange how fast she grows", "I dropped a spoon and woke her up",
           "My patience is good today even though she cried a lot", "I gently rock her when she cries",
           "I was worried about the rash but the doctor said it is fine", "He slipped back to sleep",
           "The idea of her first birthday makes me happy", "I checked the latch twice and slept"],
    "hi": ["बच्चा बिस्तर से गिर न जाए इसलिए तकिए लगा दिए", "आज बहुत थकान है, बस सोना है",
           "बेबी रोता है तो मैं उसे गोद में झुलाती हूँ", "बच्ची की प्यारी तस्वीरें खींचीं",
           "दूध पिलाते हुए वो सो गई", "पहले जन्मदिन का सोचकर खुशी होती है",
           "दवाई का समय बार बार देखना पड़ता है", "bacha gir na jaye isliye takiye laga diye",
           "aaj bahut thakan hai bas sona hai", "baby rota hai to god mein leke ghumati hoon",
           "bacchi ki pyari photos li", "use hila hila ke sulaya",
           "ajeeb lagta hai ki wo itni jaldi bada ho raha hai", "doctor ne kaha sab theek hai",
           "raat mein do baar doodh pilaya"],
    "kn": ["ಮಗು ಮಂಚದಿಂದ ಬೀಳಬಾರದು ಅಂತ ದಿಂಬು ಇಟ್ಟಿದ್ದೀನಿ", "ಇವತ್ತು ತುಂಬಾ ಆಯಾಸ, ಮಲಗಬೇಕು",
           "ಮಗು ಅತ್ತಾಗ ಎತ್ತಿಕೊಂಡು ತೂಗಿದೆ", "ಮಗುವಿನ ಫೋಟೋ ತೆಗೆದೆ", "ಹಾಲು ಕುಡಿಯುತ್ತಾ ಮಲಗಿಬಿಟ್ಟಳು",
           "ಮಗು ಇಷ್ಟು ಬೇಗ ಬೆಳೆಯೋದು ಆಶ್ಚರ್ಯ", "ಅಮ್ಮ ಬಂದು ಅಡುಗೆ ಮಾಡಿದರು",
           "magu beelbaardu anta dimbu ittiddini", "ivattu tumba sustu, malagbeku",
           "magu attaaga ettkondu toogide", "paapu photo tegde", "haalu kudita malagbittlu",
           "doctor ella sari ide andru", "ratri eradu sala haalu kottey",
           "ganda diaper change maadidru"],
    "te": ["బాబు మంచం మీద నుంచి పడకుండా దిండ్లు పెట్టాను", "ఈరోజు చాలా నీరసంగా ఉంది",
           "పాప ఏడిస్తే ఎత్తుకుని ఊయల ఊపాను", "పాప ఫోటోలు తీశాను", "పాలు తాగుతూ నిద్రపోయింది",
           "పాప ఇంత త్వరగా పెరగడం ఆశ్చర్యం", "అమ్మ వచ్చి వంట చేసింది",
           "babu padakunda dindlu pettanu", "eeroju chaala neerasanga undi",
           "papa edisthe etthukuni uyala oopanu", "papa photolu theesanu", "paalu thaguthu nidrapoyindi",
           "doctor antha baagundi annaru", "rathri rendu sarlu paalu icchanu",
           "aayana diaper marcharu"],
    "or": ["ପିଲା ଖଟରୁ ପଡ଼ି ନଯାଉ ବୋଲି ତକିଆ ରଖିଛି", "ଆଜି ବହୁତ ହାଲିଆ ଲାଗୁଛି",
           "ପିଲା କାନ୍ଦିଲେ କୋଳରେ ଧରି ଝୁଲାଇଲି", "ପିଲାର ଫଟୋ ଉଠାଇଲି", "କ୍ଷୀର ପିଉ ପିଉ ଶୋଇପଡ଼ିଲା",
           "ଛୁଆ ଏତେ ଶୀଘ୍ର ବଢୁଛି ଦେଖି ଖୁସି", "ମା ଆସି ରୋଷେଇ କଲେ",
           "pila khataru padi na jau boli takia rakhichhi", "aji bahut halia laguchhi",
           "pila kandile kolare dhari jhulaili", "pila ra photo uthaili", "khira piu piu soipadila",
           "daktara kahile saba thik achhi", "ratire dui thara khira deli",
           "swami diaper badalaile"],
}

CASES = [(LEVEL[family], text) for families in SENTENCES.values()
         for family, texts in families.items() for text in texts]


def test_enough_sentences():
    for language, families in SENTENCES.items():
        assert sorted(families) == sorted(LEVEL)
        assert all(len(t) >= (5 if language in ("en", "hi") else 3) for t in families.values())
    assert all(len(texts) >= 15 for texts in ORDINARY.values())


@pytest.mark.parametrize("level, text", CASES)
def test_family_gives_its_level(level, text):
    assert check_text(text)["level"] == level


@pytest.mark.parametrize("text", MIXED)
def test_reassurance_never_hides_real_intent(text):
    assert check_text(text)["level"] == "EMERGENCY"


@pytest.mark.parametrize("text", [t for texts in ORDINARY.values() for t in texts])
def test_ordinary_entry_stays_routine(text):
    assert check_text(text) == {"level": "ROUTINE", "matched": []}
