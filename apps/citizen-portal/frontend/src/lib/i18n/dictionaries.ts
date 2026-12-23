import type { Locale } from "@/types";

export interface Dictionary {
  common: {
    brandTagline: string;
    exploreScholarships: string;
    howItWorks: string;
    openAssistant: string;
    signIn: string;
    createAccount: string;
    signOut: string;
    save: string;
    saved: string;
    remove: string;
    viewDetails: string;
    checkEligibility: string;
    retry: string;
    cancel: string;
    confirm: string;
    back: string;
    next: string;
    submit: string;
    loading: string;
    officialLink: string;
    notPublished: string;
    lastVerified: string;
    disclaimerTitle: string;
    disclaimerBody: string;
    apiUnavailableTitle: string;
    language: string;
    demoNotice: string;
  };
  nav: {
    home: string;
    dashboard: string;
    scholarships: string;
    saved: string;
    documents: string;
    assistant: string;
    profile: string;
    settings: string;
    menu: string;
    closeMenu: string;
  };
  eligibility: {
    potentially_eligible: string;
    not_eligible: string;
    insufficient_information: string;
    guidanceNote: string;
    reviewAnswers: string;
    startAssessment: string;
    stepOf: string;
    exactIncomeLabel: string;
    incomeBandLabel: string;
    incomeBandNote: string;
    noClientCalcNotice: string;
  };
  landing: {
    eyebrow: string;
    heroTitle: string;
    heroSubtitle: string;
    categoriesTitle: string;
    categoriesSubtitle: string;
    howItWorksTitle: string;
    howItWorksSubtitle: string;
    featuresTitle: string;
    trustTitle: string;
    faqTitle: string;
    footerDisclaimer: string;
  };
  categories: {
    merit: string;
    means: string;
    category_specific: string;
    disability: string;
    gender_specific: string;
    special: string;
    gujarat_state: string;
    central: string;
  };
}

export const dictionaries: Record<Locale, Dictionary> = {
  en: {
    common: {
      brandTagline: "Scholarship Guidance for Gujarat",
      exploreScholarships: "Explore Scholarships",
      howItWorks: "How It Works",
      openAssistant: "Open AI Assistant",
      signIn: "Sign in",
      createAccount: "Create account",
      signOut: "Sign out",
      save: "Save",
      saved: "Saved",
      remove: "Remove",
      viewDetails: "View details",
      checkEligibility: "Check eligibility",
      retry: "Try again",
      cancel: "Cancel",
      confirm: "Confirm",
      back: "Back",
      next: "Next",
      submit: "Submit",
      loading: "Loading",
      officialLink: "Official portal",
      notPublished: "Not officially published",
      lastVerified: "Last verified",
      disclaimerTitle: "Guidance only — not official approval",
      disclaimerBody:
        "CivicBridge provides structured eligibility guidance based on recorded official criteria. Final eligibility, verification, and approval are determined solely by the issuing government authority.",
      apiUnavailableTitle: "Service endpoint not yet connected",
      language: "Language",
      demoNotice:
        "Preview mode: The records below are illustrative schema placeholders, not live verified government scholarship data.",
    },
    nav: {
      home: "Home",
      dashboard: "Dashboard",
      scholarships: "Scholarships",
      saved: "Saved",
      documents: "Documents",
      assistant: "AI Assistant",
      profile: "Profile",
      settings: "Settings",
      menu: "Open navigation menu",
      closeMenu: "Close navigation menu",
    },
    eligibility: {
      potentially_eligible: "Potentially eligible",
      not_eligible: "Not eligible based on known criteria",
      insufficient_information: "Insufficient information",
      guidanceNote:
        "Eligibility status is evaluated exclusively by the backend deterministic rule engine—never guessed in the browser or overridden by an AI model.",
      reviewAnswers: "Review your answers before submission",
      startAssessment: "Start eligibility check",
      stepOf: "Step",
      exactIncomeLabel: "Exact annual family income (INR, optional)",
      incomeBandLabel: "Provisional annual income band (optional)",
      incomeBandNote:
        "Income bands are provisional guidance ranges. Exact income takes precedence if provided; overlapping bands return Insufficient information.",
      noClientCalcNotice:
        "Eligibility is computed only by Scholarship Services' deterministic Python rule engine.",
    },
    landing: {
      eyebrow: "Undergraduate & Postgraduate Students · Gujarat, India",
      heroTitle: "Clear, source-backed scholarship guidance without the guesswork.",
      heroSubtitle:
        "Discover Gujarat state and selected central government scholarships, understand exact eligibility conditions, prepare scheme-specific documents, and navigate directly to official portals.",
      categoriesTitle: "Scholarship Categories Covered",
      categoriesSubtitle:
        "Organized across Gujarat state and selected central government schemes for UG and PG students.",
      howItWorksTitle: "How CivicBridge Works",
      howItWorksSubtitle:
        "Built for clarity, minimal data collection, and transparent reasoning at every step.",
      featuresTitle: "Designed for Real Student Decisions",
      trustTitle: "Privacy, Consent & Transparency First",
      faqTitle: "Frequently Asked Questions",
      footerDisclaimer:
        "CivicBridge is an independent guidance project and is not affiliated with, endorsed by, or operated by any government department. Always confirm final criteria and deadlines on the official government portal before applying.",
    },
    categories: {
      merit: "Merit-based",
      means: "Means-based",
      category_specific: "Category-specific",
      disability: "Disability-related",
      gender_specific: "Gender-specific",
      special: "Special schemes",
      gujarat_state: "Gujarat State",
      central: "Central Government",
    },
  },
  gu: {
    common: {
      brandTagline: "ગુજરાત માટે શિષ્યવૃત્તિ માર્ગદર્શન",
      exploreScholarships: "શિષ્યવૃત્તિઓ જુઓ",
      howItWorks: "કેવી રીતે કાર્ય કરે છે",
      openAssistant: "AI સહાયક ખોલો",
      signIn: "સાઇન ઇન",
      createAccount: "ખાતું બનાવો",
      signOut: "સાઇન આઉટ",
      save: "સાચવો",
      saved: "સાચવેલ",
      remove: "દૂર કરો",
      viewDetails: "વિગતો જુઓ",
      checkEligibility: "પાત્રતા તપાસો",
      retry: "ફરી પ્રયાસ કરો",
      cancel: "રદ કરો",
      confirm: "પુષ્ટિ કરો",
      back: "પાછળ",
      next: "આગળ",
      submit: "સબમિટ કરો",
      loading: "લોડ થઈ રહ્યું છે",
      officialLink: "સત્તાવાર પોર્ટલ",
      notPublished: "સત્તાવાર રીતે જાહેર થયું નથી",
      lastVerified: "છેલ્લે ચકાસેલ",
      disclaimerTitle: "માત્ર માર્ગદર્શન — સત્તાવાર મંજૂરી નથી",
      disclaimerBody:
        "CivicBridge નોંધાયેલા સત્તાવાર માપદંડોના આધારે માત્ર માર્ગદર્શન આપે છે. અંતિમ પાત્રતા, ચકાસણી અને મંજૂરી સંબંધિત સરકારી વિભાગ દ્વારા જ નક્કી થાય છે.",
      apiUnavailableTitle: "સેવા એન્ડપોઇન્ટ હજુ જોડાયેલ નથી",
      language: "ભાષા",
      demoNotice:
        "પૂર્વાવલોકન મોડ: નીચેની વિગતો માત્ર નમૂનારૂપ છે, જીવંત ચકાસેલ સરકારી શિષ્યવૃત્તિ ડેટા નથી.",
    },
    nav: {
      home: "હોમ",
      dashboard: "ડેશબોર્ડ",
      scholarships: "શિષ્યવૃત્તિઓ",
      saved: "સાચવેલ",
      documents: "દસ્તાવેજો",
      assistant: "AI સહાયક",
      profile: "પ્રોફાઇલ",
      settings: "સેટિંગ્સ",
      menu: "મેનૂ ખોલો",
      closeMenu: "મેનૂ બંધ કરો",
    },
    eligibility: {
      potentially_eligible: "સંભવતઃ પાત્ર",
      not_eligible: "જાણીતા માપદંડો મુજબ અપાત્ર",
      insufficient_information: "અપૂરતી માહિતી",
      guidanceNote:
        "પાત્રતાનું મૂલ્યાંકન માત્ર બેકએન્ડના નિયમ-આધારિત એન્જિન દ્વારા જ કરવામાં આવે છે.",
      reviewAnswers: "સબમિટ કરતાં પહેલાં જવાબો તપાસો",
      startAssessment: "પાત્રતા તપાસ શરૂ કરો",
      stepOf: "પગલું",
      exactIncomeLabel: "ચોક્કસ વાર્ષિક કૌટુંબિક આવક (રૂ., વૈકલ્પિક)",
      incomeBandLabel: "અસ્થાયી વાર્ષિક આવક શ્રેણી (વૈકલ્પિક)",
      incomeBandNote:
        "આવક શ્રેણીઓ અસ્થાયી માર્ગદર્શન શ્રેણીઓ છે. ચોક્કસ આવક આપવામાં આવે તો તેને પ્રાથમિકતા મળશે.",
      noClientCalcNotice:
        "પાત્રતાની ગણતરી માત્ર Scholarship Services ના બેકએન્ડ નિયમ એન્જિન દ્વારા થાય છે.",
    },
    landing: {
      eyebrow: "સ્નાતક અને અનુસ્નાતક વિદ્યાર્થીઓ · ગુજરાત, ભારત",
      heroTitle: "અંદાજ વગર, સત્તાવાર સ્ત્રોત-આધારિત શિષ્યવૃત્તિ માર્ગદર્શન.",
      heroSubtitle:
        "ગુજરાત રાજ્ય અને પસંદગીની કેન્દ્ર સરકારી શિષ્યવૃત્તિઓ શોધો, પાત્રતાની શરતો સમજો, દસ્તાવેજોની તૈયારી કરો અને સત્તાવાર પોર્ટલ સુધી પહોંચો.",
      categoriesTitle: "શિષ્યવૃત્તિ શ્રેણીઓ",
      categoriesSubtitle: "UG અને PG વિદ્યાર્થીઓ માટે રાજ્ય અને કેન્દ્ર સરકારી યોજનાઓ.",
      howItWorksTitle: "CivicBridge કેવી રીતે કાર્ય કરે છે",
      howItWorksSubtitle: "દરેક પગલે સ્પષ્ટતા, ઓછા ડેટાનો સંગ્રહ અને પારદર્શિતા.",
      featuresTitle: "વિદ્યાર્થીઓના સાચા નિર્ણયો માટે રચાયેલ",
      trustTitle: "ગોપનીયતા, સંમતિ અને પારદર્શિતા",
      faqTitle: "વારંવાર પૂછાતા પ્રશ્નો",
      footerDisclaimer:
        "CivicBridge એ સ્વતંત્ર માર્ગદર્શન પ્રોજેક્ટ છે અને કોઈ સરકારી વિભાગ સાથે સંકળાયેલ નથી. અરજી પહેલાં હંમેશા સત્તાવાર પોર્ટલ પર માહિતી ચકાસો.",
    },
    categories: {
      merit: "મેરિટ-આધારિત",
      means: "આવક-આધારિત",
      category_specific: "વર્ગ-વિશિષ્ટ",
      disability: "દિવ્યાંગજન સંબંધિત",
      gender_specific: "લિંગ-વિશિષ્ટ",
      special: "વિશેષ યોજનાઓ",
      gujarat_state: "ગુજરાત રાજ્ય",
      central: "કેન્દ્ર સરકાર",
    },
  },
  hi: {
    common: {
      brandTagline: "गुजरात के लिए छात्रवृत्ति मार्गदर्शन",
      exploreScholarships: "छात्रवृत्तियां देखें",
      howItWorks: "यह कैसे काम करता है",
      openAssistant: "AI सहायक खोलें",
      signIn: "साइन इन",
      createAccount: "खाता बनाएं",
      signOut: "साइन आउट",
      save: "सहेजें",
      saved: "सहेजी गई",
      remove: "हटाएं",
      viewDetails: "विवरण देखें",
      checkEligibility: "पात्रता जांचें",
      retry: "पुनः प्रयास करें",
      cancel: "रद्द करें",
      confirm: "पुष्टि करें",
      back: "पीछे",
      next: "आगे",
      submit: "जमा करें",
      loading: "लोड हो रहा है",
      officialLink: "आधिकारिक पोर्टल",
      notPublished: "आधिकारिक रूप से प्रकाशित नहीं",
      lastVerified: "अंतिम सत्यापन",
      disclaimerTitle: "केवल मार्गदर्शन — आधिकारिक स्वीकृति नहीं",
      disclaimerBody:
        "CivicBridge दर्ज आधिकारिक मानदंडों के आधार पर केवल मार्गदर्शन प्रदान करता है। अंतिम पात्रता, सत्यापन और स्वीकृति केवल संबंधित सरकारी विभाग द्वारा तय होती है।",
      apiUnavailableTitle: "सेवा एंडपॉइंट अभी जुड़ा नहीं है",
      language: "भाषा",
      demoNotice:
        "पूर्वावलोकन मोड: नीचे दिए गए रिकॉर्ड केवल नमूना हैं, लाइव सत्यापित सरकारी छात्रवृत्ति डेटा नहीं हैं।",
    },
    nav: {
      home: "होम",
      dashboard: "डैशबोर्ड",
      scholarships: "छात्रवृत्तियां",
      saved: "सहेजी गई",
      documents: "दस्तावेज़",
      assistant: "AI सहायक",
      profile: "प्रोफ़ाइल",
      settings: "सेटिंग्स",
      menu: "मेनू खोलें",
      closeMenu: "मेनू बंद करें",
    },
    eligibility: {
      potentially_eligible: "संभवतः पात्र",
      not_eligible: "ज्ञात मानदंडों के आधार पर अपात्र",
      insufficient_information: "अपर्याप्त जानकारी",
      guidanceNote:
        "पात्रता का मूल्यांकन केवल बैकएंड के नियम-आधारित इंजन द्वारा किया जाता है—ब्राउज़र या AI मॉडल द्वारा अनुमान नहीं लगाया जाता।",
      reviewAnswers: "जमा करने से पहले उत्तरों की समीक्षा करें",
      startAssessment: "पात्रता जांच शुरू करें",
      stepOf: "चरण",
      exactIncomeLabel: "सटीक वार्षिक पारिवारिक आय (₹, वैकल्पिक)",
      incomeBandLabel: "अस्थायी वार्षिक आय सीमा (वैकल्पिक)",
      incomeBandNote:
        "आय सीमाएं अस्थायी मार्गदर्शन श्रेणियां हैं। सटीक आय देने पर उसे प्राथमिकता मिलती है।",
      noClientCalcNotice:
        "पात्रता की गणना केवल Scholarship Services के बैकएंड नियम इंजन द्वारा की जाती है।",
    },
    landing: {
      eyebrow: "स्नातक और स्नातकोत्तर छात्र · गुजरात, भारत",
      heroTitle: "बिना अनुमान के, आधिकारिक स्रोत-आधारित छात्रवृत्ति मार्गदर्शन।",
      heroSubtitle:
        "गुजरात राज्य और चयनित केंद्र सरकार की छात्रवृत्तियां खोजें, पात्रता शर्तें समझें, दस्तावेज़ तैयार करें और सीधे आधिकारिक पोर्टल पर जाएं।",
      categoriesTitle: "छात्रवृत्ति श्रेणियां",
      categoriesSubtitle: "UG और PG छात्रों के लिए राज्य और केंद्र सरकार की योजनाएं।",
      howItWorksTitle: "CivicBridge कैसे काम करता है",
      howItWorksSubtitle: "हर चरण पर स्पष्टता, न्यूनतम डेटा संग्रह और पारदर्शिता।",
      featuresTitle: "छात्रों के वास्तविक निर्णयों के लिए डिज़ाइन किया गया",
      trustTitle: "गोपनीयता, सहमति और पारदर्शिता",
      faqTitle: "अक्सर पूछे जाने वाले प्रश्न",
      footerDisclaimer:
        "CivicBridge एक स्वतंत्र मार्गदर्शन प्रोजेक्ट है और किसी सरकारी विभाग से संबद्ध नहीं है। आवेदन से पहले हमेशा आधिकारिक पोर्टल पर विवरण सत्यापित करें।",
    },
    categories: {
      merit: "मेधा-आधारित",
      means: "आय-आधारित",
      category_specific: "श्रेणी-विशिष्ट",
      disability: "दिव्यांगजन संबंधी",
      gender_specific: "लिंग-विशिष्ट",
      special: "विशेष योजनाएं",
      gujarat_state: "गुजरात राज्य",
      central: "केंद्र सरकार",
    },
  },
};

export const LOCALE_OPTIONS: Array<{ code: Locale; label: string; nativeLabel: string }> = [
  { code: "en", label: "English", nativeLabel: "English" },
  { code: "gu", label: "Gujarati", nativeLabel: "ગુજરાતી" },
  { code: "hi", label: "Hindi", nativeLabel: "हिन्दी" },
];
