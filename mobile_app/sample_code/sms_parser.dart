// Test script to verify SMS parser name extraction
//import 'lib/services/sms_parser.dart';

import 'dart:developer' as developer;
import 'sms_parser_test_cases.dart';

const String _logTag = '[SMS_PARSER]';

/// Enhanced SMS Parser Service for Indian Banks
/// Handles credit/debit transactions with improved detection and filtering
/// Works in both foreground and background, excludes request/autopay messages
class EnhancedSmsParser {

  // ===== SENDER ID WHITELIST =====
  // In India, TRAI assigns alphanumeric sender IDs to banks.
  // Format: XX-BANKID (where XX = AD, VM, BZ, JD, etc.)
  // Only SMS from these senders should be treated as potential transactions.
  
      static final List<RegExp> _balancePatterns = [
          RegExp(
  r'(?:total\s+bal|clr\s+bal|clear\s+bal)\s*[:\-]?\s*(?:rs\.?|inr\.?|₹)?\s*([\d,]+(?:\.\d{1,2})?)',
  caseSensitive: false,
),
      RegExp(r'(?:available\s+balance|available\s+bal|avl\s*bal|avail\s*bal|bal(?:ance)?\s*(?:is|:))\s*(?:rs\.?|inr\.?|₹)?\s*([\d,]+(?:\.\d{1,2})?)', caseSensitive: false),
    
      // Backup generic pattern
      RegExp(r'(?:rs\.?|₹)\s*([\d,]+(?:\.\d{1,2})?)\s*(?:is\s+)?(?:your\s+)?(?:available\s+)?balance', caseSensitive: false),
    ];
  static final RegExp _bankSenderPattern = RegExp(
    r'(?:^|-)(?:'
    // SBI
    r'SBI\w*|SBIBNK|SBIPSG|SBIINB|SBMSBI|SBICRD'
    // HDFC
    r'|HDFCBK|HDFCBN|HDFCRD|HDFC\w*'
    // ICICI
    r'|ICICIB|ICICIC|ICICRD|ICICI\w*'
    // AXIS
    r'|AXISBK|AXISBN|AXISCR|AXIS\w*'
    // KOTAK
    r'|KOTAKB|KOTAKM|KOTAK\w*'
    // CANARA
    r'|CANBNK|CANARA|CANBK\w*'
    // PNB
    r'|PNBSMS|PUNBNK|PNB\w*'
    // BOB
    r'|BOBRDA|BOBSMS|BOB\w*'
    // UNION
    r'|UBISMS|UNIBNK|UNIONB\w*'
    // INDIAN
    r'|INDBNK|INDIAN\w*'
    // CENTRAL
    r'|CENBNK|CBOI\w*'
    // BOI
    r'|BKOFIN|BOISMS|BOI\w*'
    // UCO
    r'|UCOBSM|UCOBK\w*'
    // BANK OF MAHARASHTRA
    r'|MAHABK|BOM\w*'
    // PUNJAB & SIND
    r'|PSBSMS|PSB\w*'
    // INDUSIND
    r'|IDFCFB|IDFCBK|INDUSB|INDUS\w*'
    // YES
    r'|YESBK\w*|YESBNK'
    // IDFC
    r'|IDFC\w*'
    // BANDHAN
    r'|BANDHB|BANDHN\w*'
    // RBL
    r'|RBLBNK|RBL\w*'
    // FEDERAL
    r'|FEDBNK|FEDBK\w*'
    // IDBI
    r'|IDBIBK|IDBI\w*'
    // REGIONAL BANKS
    r'|SIBSMS|SIB\w*|KBLBNK|KBL\w*|KVBSMS|KVB\w*|TMBSMS|TMB\w*'
    r'|CUBSMS|CUB\w*|JKBANK|JKB\w*'
    // FOREIGN BANKS
    r'|CITIBK|CITIBN|HSBCBK|HSBC\w*|STANCR|SCBANK|DBS\w*|DEUTBK|BARCLY'
    // PAYMENT BANKS
    r'|PAYTMB|AIRPAY|FINOPB|INDPST|JIOPAY'
    // SMALL FINANCE BANKS
    r'|AUBANK|EQUBNK|UJJIVN|UTKRSH|ESAFBK|SURYDM'
    // COOPERATIVE BANKS
    r'|SARABN|COSBNK|MEHSNB'
    // NBFC / Card companies
    r'|BAJFIN|AMBFIN|TATCAP'
    // Generic bank SMS patterns
    r'|\w*BANK\w*|\w*BNK\w*|\w*CRDCR\w*'
    r')(?:$|-|\s)',
    caseSensitive: false,
  );
  
  static double? _extractAvailableBalance(String body) {
  for (final pattern in _balancePatterns) {
    final match = pattern.firstMatch(body);
    if (match != null && match.groupCount >= 1) {
      final balStr = match.group(1)?.replaceAll(',', '').trim();
      if (balStr != null) {
        final balance = double.tryParse(balStr);
        if (balance != null && balance >= 0) {
          return balance;
        }
      }
    }
  }
  return null;
}

  /// Check if SMS sender is a known bank/financial institution
  static bool isBankSender(String sender) {
  if (sender.isEmpty) return false;

  final upper = sender.toUpperCase();

  return upper.contains('ICICI') ||
         upper.contains('HDFC') ||
         upper.contains('SBI') ||
         upper.contains('AXIS') ||
         upper.contains('KOTAK') ||
         upper.contains('CANBNK') ||
         upper.contains('CANARA') ||
         upper.contains('PNB') ||
         upper.contains('IDFC') ||
         upper.contains('BOB') ||
         upper.contains('UNION') ||
         upper.contains('YES') ||
         upper.contains('RBL') ||
         upper.contains('FED') ||
         upper.contains('IDBI') ||
         upper.contains('CENTBK') ||
         upper.contains('CBOI') ||
         upper.contains('SLCEIT') ||
         upper.contains('SLICE');
         
}

  // Patterns to detect autopay/recurring messages specifically
  static final List<RegExp> _autopayPatterns = [
    RegExp(r'\b(?:autopay|auto.*pay|auto.*debit)\b', caseSensitive: false),
    RegExp(r'\b(?:recurring|standing.*instruction|si |si-|mandate|nach|ecs)\b', caseSensitive: false),
    RegExp(r'\b(?:subscription|auto.*renewal|auto.*charged)\b', caseSensitive: false),
    RegExp(r'\b(?:scheduled.*payment|scheduled.*debit|scheduled.*transfer)\b', caseSensitive: false),
  ];

  // Pattern to detect REVOKED autopay mandates (e.g. ICICI revoke SMS)
  static final RegExp _revokedAutopayPattern = RegExp(
    r'auto\s*pay.*mandate.*(?:successfully\s+)?revok|mandate.*successfully\s+revok|successfully\s+revoked\s+towards',
    caseSensitive: false,
  );

  // Pattern to detect REMINDER (future debit notifications — should be discarded)
  static final RegExp _autopayReminderPattern = RegExp(
    r'will\s+be\s+debited.*(?:autopay|mandate|nach)|'
    r'(?:account|a/c|acct).*will\s+be\s+debited.*(?:towards|for).*autopay|'
    r'upcoming.*autopay|autopay.*upcoming|'
    r'your\s+account\s+will\s+be\s+debited\s+with.*autopay|'
    r'autopay.*(?:scheduled|upcoming)|(?:scheduled|upcoming).*autopay',
    caseSensitive: false,
  );

  // Hard exclusion: request-to-pay / collect requests are not completed transactions
  static final List<RegExp> _pendingRequestPatterns = [
    RegExp(r'\bcollect\s+request\b', caseSensitive: false),
    RegExp(r'\brequested\s+money\b', caseSensitive: false),
    RegExp(r'\bon\s+approving\s+the\s+request\b', caseSensitive: false),
    RegExp(r'\blog\s+in\s+to\s+the\s+.*\s+app\s+to\s+authori[sz]e\b', caseSensitive: false),
    RegExp(r'\bwill\s+be\s+debited\b.*\bon\s+approv', caseSensitive: false),
    RegExp(r'\bupi\s+mandate\s+collect\b', caseSensitive: false),
  ];

  /// Check if a message body is an autopay/recurring message
  static bool isAutopayMessage(String body) {
    for (final pattern in _autopayPatterns) {
      if (pattern.hasMatch(body)) return true;
    }
    return false;
  }

  // Patterns to exclude (requests, failed transactions, etc.)
  static final List<RegExp> _excludePatterns = [
    // Request messages
    RegExp(r'\b(?:request|requested|req|requesting)\b', caseSensitive: false),
    RegExp(r'\b(?:pending|awaiting|waiting|scheduled)\b', caseSensitive: false),
    RegExp(r'\b(?:failed|declined|unsuccessful|rejected|not.*processed)\b', caseSensitive: false),
    RegExp(r'\b(?:insufficient|limit exceeded|blocked|frozen)\b', caseSensitive: false),

    // OTP and verification
    RegExp(r'\b(?:otp|one.*time.*password|verification.*code|verify)\b', caseSensitive: false),

    // Balance inquiries (should not be logged)
    RegExp(r'\b(?:balance.*is|bal.*is|available.*balance|current.*balance|check.*balance)\b', caseSensitive: false),
    RegExp(r'\bavail.*bal\b.*\d', caseSensitive: false),

    // Login/registration messages
    RegExp(r'\b(?:login|register|signup|verification|confirm|activate)\b', caseSensitive: false),

    // Promotional/offers (should not be logged)
    RegExp(r'\b(?:offer|promo|discount|cashback.*offer|reward.*points|scratch.*card)\b', caseSensitive: false),

    // Reminders and alerts
    RegExp(r'\b(?:reminder|due.*date|payment.*due|bill.*due)\b', caseSensitive: false),
  ];

  // ===== SPAM, PROMOTIONAL & FRAUD DETECTION =====
  // These run BEFORE transaction detection to filter out fake/promo messages
  static final List<RegExp> _spamPromoFraudPatterns = [
    // --- Telecom / ISP promotions ---
    RegExp(r'\bvoucher\b', caseSensitive: false),
    RegExp(r'\blifetime\s+free\b', caseSensitive: false),
    // RegExp(r'\bcredit\s+card\b', caseSensitive: false),
    RegExp(r'\bapply\s+https?://', caseSensitive: false),
    RegExp(r'\btop\s+brands\b', caseSensitive: false),
    RegExp(r'\bplan\s+expired\b', caseSensitive: false),
    RegExp(r'\brecharge\s+on\s+\w', caseSensitive: false),
    RegExp(r'\brecharge\s+now\b', caseSensitive: false),
    RegExp(r'\brecharge\s+your\b', caseSensitive: false),
    RegExp(r'\brecharge\s+with\s+(?:jio|airtel|vi|bsnl|vodafone)\b', caseSensitive: false),
    RegExp(r'\bget\s+upto\s+(?:rs\.?|₹)', caseSensitive: false),
    RegExp(r'\brecharges?\s+by\s+paying\b', caseSensitive: false),
    RegExp(r'\bunlock\s+(?:unlimited|5g|4g|data|speed)\b', caseSensitive: false),
    RegExp(r'\bstay\s+connected\b', caseSensitive: false),
    RegExp(r'\bupgrade\s+to\s+(?:our|the|a)\s+(?:rs|₹|plan)\b', caseSensitive: false),
    RegExp(r'\b(?:5g|4g)\s+(?:data|speed|phone|plan)\b', caseSensitive: false),
    RegExp(r'\bfor\s+self\s*&\s*family\b', caseSensitive: false),

    // --- Suspicious / phishing shortened URLs ---
    RegExp(r'https?://(?:\w{1,4}\d\.in|tinyx\.in|cutt\.ly|bit\.do|tinyurl\.com|bnc\.lt|rb\.gy)', caseSensitive: false),
    RegExp(r'\b(?:hdfcbk\.io|gpay\.app\.goo\.gl|p\.paytm\.me)\b', caseSensitive: false),

    // --- Fraud / scam: fake credit, loan offers ---
    RegExp(r'\bclaim\s+now\b', caseSensitive: false),
    RegExp(r'\bapply\s*&\s*claim\b', caseSensitive: false),
    RegExp(r'\bloan\s+is\s+ready\b', caseSensitive: false),
    RegExp(r'\b(?:pre[- ]?approved|instant)\s+(?:personal\s+)?loan\b', caseSensitive: false),
    RegExp(r'credited.*?(?:claim|apply|click|https?://)', caseSensitive: false),

    // --- Job / recruitment scams ---
    RegExp(r'\b(?:earn|get)\s+(?:a\s+)?(?:stipend|salary)\b', caseSensitive: false),
    RegExp(r'\b(?:part[- ]?time|full[- ]?time)\s+(?:job|work|recruitment|earning)\b', caseSensitive: false),
    RegExp(r'\battending\s+salary\b', caseSensitive: false),
    RegExp(r'\b(?:job|recruitment)\b.*\b(?:apply|click|whatsapp)\b', caseSensitive: false),

    // --- Promotional cashback / offers (non-transactional) ---
    RegExp(r'\binstant\s+cashback\b', caseSensitive: false),
    RegExp(r'\bcashback\s+on\s+(?:purchase|shopping|transaction|recharge)\b', caseSensitive: false),
    RegExp(r'\bavail\s+now\b', caseSensitive: false),
    RegExp(r'\bget\s+(?:rs\.?|₹|inr\.?)\s*[\d,]+\s*\*?\s*(?:instant\s+)?(?:cashback|voucher|reward|off)\b', caseSensitive: false),

    // --- WhatsApp / social media scams ---
    RegExp(r'\b(?:pls|please)\s+whatsapp\b', caseSensitive: false),
    RegExp(r'\bwhatsapp\s+at\s+https?://', caseSensitive: false),

    // --- Credit card offers (non-transactional) ---
    RegExp(r'\bcredit\s+(?:card|limit).*\b(?:apply|waiting|offer)\b', caseSensitive: false),
    RegExp(r'\bcredit\s+card.*\bcashback\b', caseSensitive: false),

    // --- Bill reminders & due notifications (non-transactional) ---
    RegExp(r'\bbill.*\bdue\b.*\bpay\b', caseSensitive: false),
    RegExp(r'\bimportant\b.*\bbill\b.*\bdue\b', caseSensitive: false),
    RegExp(r'\bdue\s+on\s+\d+[-/]\w+[-/]\d+', caseSensitive: false),

    // --- Future/pending refunds (not completed yet) ---
    RegExp(r'\brefunded.*should\s+reflect\b', caseSensitive: false),
    RegExp(r'\bshould\s+reflect.*\bworking\s+days\b', caseSensitive: false),

    // --- Credit score / EMI / instant loan spam ---
    RegExp(r'\bcredit\s+score\b.*\b(?:won|apply|claim)\b', caseSensitive: false),
    RegExp(r'\bcibil\b.*\b(?:emi|claim|apply)\b', caseSensitive: false),
    RegExp(r'\bno\s+bank\s+visit\s+needed\b', caseSensitive: false),
    RegExp(r'\bat\s+an?\s+emi\s+of\b', caseSensitive: false),

    // --- Order notifications (not bank account transactions) ---
    RegExp(r'\bthanks\s+for\s+placing\s+order\b', caseSensitive: false),
    RegExp(r'\bwe\s+have\s+received\s+your\s+order\b', caseSensitive: false),

    // --- Generic scam / earning spam ---
    RegExp(r'\bearned\s+using\s+no-?app\s+method\b', caseSensitive: false),
    RegExp(r'\bjoin\s+before\s+entry\s+link\s+expires\b', caseSensitive: false),

    // --- Utility/compliance certificate messages ---
    RegExp(r'\bpuc\s+certificate\b', caseSensitive: false),
    RegExp(r'\bexcluding\s+gst\b', caseSensitive: false),
  ];

  static final Map<String, RegExp> _bankPatterns = {
    // ===== PUBLIC SECTOR BANKS =====
    'SBI': RegExp(r'\b(?:SBI|STATE BANK|SBIN|STATE BANK OF INDIA|STATEBANK)\b', caseSensitive: false),
    'SLICE': RegExp(r'\b(?:SLICE|SLIC|SLICEIT)\b', caseSensitive: false),
    'BOB': RegExp(r'\b(?:BOB|BANK OF BARODA|BARODA|BOBCRD)\b', caseSensitive: false),
    'CANARA': RegExp(r'\b(?:CANARA|CANARA BANK|CANBK)\b', caseSensitive: false),
    'PNB': RegExp(r'\b(?:PNB|PUNJAB NATIONAL|PUNJAB NATIONAL BANK)\b', caseSensitive: false),
    'UNION': RegExp(r'\b(?:UNION|UNION BANK|UNION BANK OF INDIA)\b', caseSensitive: false),
    'INDIAN': RegExp(r'\b(?:INDIAN BANK|INDIAN BNK)\b', caseSensitive: false),
    'CENTRAL': RegExp(r'\b(?:CENTRAL BANK|CENTRAL BANK OF INDIA|CBOI)\b', caseSensitive: false),
    'BANK_OF_INDIA': RegExp(r'\b(?:BANK OF INDIA|BOI|BANKOFINDIA)\b', caseSensitive: false),
    'UCO': RegExp(r'\b(?:UCO|UCO BANK|UCOBANK)\b', caseSensitive: false),
    'BANK_OF_MAHARASHTRA': RegExp(r'\b(?:BANK OF MAHARASHTRA|MAHARASHTRA|BOM)\b', caseSensitive: false),
    'PUNJAB_SIND': RegExp(r'\b(?:PUNJAB.*SIND|PSB|PUNJAB AND SIND)\b', caseSensitive: false),

    // ===== MAJOR PRIVATE BANKS =====
    'HDFC': RegExp(r'(?<!\.)\b(?:HDFC|HDFC BANK|HDFCBANK)\b(?!\.)', caseSensitive: false),
    'ICICI': RegExp(r'\b(?:ICICI|ICICI BANK|ICICIBANK|ICICIBK)\b', caseSensitive: false),
    'AXIS': RegExp(r'\b(?:AXIS|AXIS BANK|AXISBANK|AXISNB)\b', caseSensitive: false),
    'KOTAK': RegExp(r'\b(?:KOTAK|KOTAK MAHINDRA|KOTAKBANK|KMB)\b', caseSensitive: false),
    'INDUSIND': RegExp(r'\b(?:INDUSIND|INDUSIND BANK|INDUSLND)\b', caseSensitive: false),
    'YES': RegExp(r'\b(?:YES BANK|YESBANK|YESBK)\b', caseSensitive: false),
    'IDFC': RegExp(r'\b(?:IDFC|IDFCBK|IDFC FIRST|IDFCFIRST)\b', caseSensitive: false),
    'BANDHAN': RegExp(r'\b(?:BANDHAN|BANDHAN BANK)\b', caseSensitive: false),
    'RBL': RegExp(r'\b(?:RBL|RBL BANK|RBLBANK)\b', caseSensitive: false),
    'FEDERAL': RegExp(r'\b(?:FEDERAL|FEDERAL BANK|FEDERALBK)\b', caseSensitive: false),
    'IDBI': RegExp(r'\b(?:IDBI|IDBI BANK)\b', caseSensitive: false),

    // ===== REGIONAL BANKS =====
    'SOUTH_INDIAN': RegExp(r'\b(?:SOUTH INDIAN|SIB|SOUTHINDIAN)\b', caseSensitive: false),
    'KARNATAKA': RegExp(r'\b(?:KARNATAKA BANK|KARNATAKABANK|KBL)\b', caseSensitive: false),
    'KARUR_VYSYA': RegExp(r'\b(?:KARUR|KVB|KARUR VYSYA)\b', caseSensitive: false),
    'TAMILNAD_MERCANTILE': RegExp(r'\b(?:TMB|TAMILNAD|TAMILNADU MERCANTILE)\b', caseSensitive: false),
    'LAKSHMI_VILAS': RegExp(r'\b(?:LAKSHMI|LVB|LAKSHMI VILAS)\b', caseSensitive: false),
    'DHANALAKSHMI': RegExp(r'\b(?:DHANALAKSHMI|DHANBANK)\b', caseSensitive: false),
    'CITY_UNION': RegExp(r'\b(?:CITY UNION|CUB)\b', caseSensitive: false),
    'JAMMU_KASHMIR': RegExp(r'\b(?:JAMMU|JK BANK|JAMMU AND KASHMIR)\b', caseSensitive: false),

    // ===== FOREIGN BANKS =====
    'CITI': RegExp(r'\b(?:CITI|CITIBANK|CITI BANK|CITICRD)\b', caseSensitive: false),
    'HSBC': RegExp(r'\b(?:HSBC|HSBC BANK)\b', caseSensitive: false),
    'STANDARD_CHARTERED': RegExp(r'\b(?:STANDARD CHARTERED|STANCHART|SCB)\b', caseSensitive: false),
    'DBS': RegExp(r'\b(?:DBS|DBS BANK|DBSBANK)\b', caseSensitive: false),
    'DEUTSCHE': RegExp(r'\b(?:DEUTSCHE|DEUTSCHE BANK)\b', caseSensitive: false),
    'BARCLAYS': RegExp(r'\b(?:BARCLAYS|BARCLAYS BANK)\b', caseSensitive: false),

    // ===== PAYMENT BANKS =====
    'PAYTM_PAYMENTS': RegExp(r'\b(?:PAYTM PAYMENTS|PAYTM BANK|PAYTMPB)\b', caseSensitive: false),
    'AIRTEL': RegExp(r'\b(?:AIRTEL PAYMENTS|AIRTEL BANK)\b', caseSensitive: false),
    'FINO': RegExp(r'\b(?:FINO PAYMENTS|FINO BANK)\b', caseSensitive: false),
    'INDIA_POST': RegExp(r'\b(?:INDIA POST|POST PAYMENTS)\b', caseSensitive: false),
    'JIO': RegExp(r'\b(?:JIO PAYMENTS|JIO BANK)\b', caseSensitive: false),

    // ===== SMALL FINANCE BANKS =====
    'AU': RegExp(r'\b(?:AU BANK|AU SMALL FINANCE|AUBANK)\b', caseSensitive: false),
    'EQUITAS': RegExp(r'\b(?:EQUITAS|EQUITAS BANK)\b', caseSensitive: false),
    'UJJIVAN': RegExp(r'\b(?:UJJIVAN|UJJIVAN BANK)\b', caseSensitive: false),
    'UTKARSH': RegExp(r'\b(?:UTKARSH|UTKARSH BANK)\b', caseSensitive: false),
    'ESAF': RegExp(r'\b(?:ESAF|ESAF BANK)\b', caseSensitive: false),
    'SURYODAY': RegExp(r'\b(?:SURYODAY|SURYODAY BANK)\b', caseSensitive: false),

    // ===== COOPERATIVE BANKS =====
    'SARASWAT': RegExp(r'\b(?:SARASWAT|SARASWAT BANK)\b', caseSensitive: false),
    'COSMOS': RegExp(r'\b(?:COSMOS|COSMOS BANK)\b', caseSensitive: false),
    'MEHSANA': RegExp(r'\b(?:MEHSANA|MEHSANA URBAN)\b', caseSensitive: false),

    // ===== UPI APPS (Major Platforms) =====
    'PHONEPE': RegExp(r'(?<!\.)\b(?:PHONEPE|PHONE\s?PAY|PHONEPE PAYMENTS)\b', caseSensitive: false),
    'GOOGLEPAY': RegExp(r'(?<!\.)\b(?:GOOGLE\s?PAY|GOOGLEPAY|TEZ)\b(?!\.)', caseSensitive: false),
    'PAYTM': RegExp(r'(?<!\.)\b(?:PAYTM UPI|PAYTM PAYMENTS)\b|(?<![./])\bPAYTM\b(?![./])', caseSensitive: false),
    'AMAZONPAY': RegExp(r'\b(?:AMAZON PAY|APAY|AMAZONPAY)\b', caseSensitive: false),
    'BHIM': RegExp(r'\b(?:BHIM|BHIM UPI|BHIMUPI)\b', caseSensitive: false),
    'WHATSAPP': RegExp(r'\b(?:WHATSAPP\s+PAY|WHATSAPP\s+PAYMENTS|WAPAY)\b', caseSensitive: false),
    'CRED': RegExp(r'\b(?:CRED|CRED PAY|CREDPAY)\b', caseSensitive: false),
    'MOBIKWIK': RegExp(r'(?<!/)\b(?:MOBIKWIK|MOBI\s?KWIK)\b', caseSensitive: false),
  };

  static final List<RegExp> _amountPatterns = [
      RegExp(
  r'(?:credited|debited)\s+by\s+(?:rs\.?|inr\.?|₹)?\s*([\d,]+(?:\.\d{1,2})?)',
  caseSensitive: false,
),
      RegExp(
  r'\b([\d,]+(?:\.\d{1,2})?)\s+(?:paid|debited|credited|sent|received)\b',
  caseSensitive: false),
    // Standard INR patterns
    RegExp(r'(?:rs\.?|inr\.?|₹)\s?([\d,]+(?:\.\d{1,2})?)', caseSensitive: false),
    RegExp(r'([\d,]+(?:\.\d{1,2})?)\s?(?:rs\.?|inr\.?|₹)', caseSensitive: false),

    // Transaction keyword + amount
    RegExp(r'(?:debited|credited|sent|received|withdrawn|charged|deducted|paid|spent|transferred)\s*(?:rs\.?|inr\.?|₹)?\s*([\d,]+(?:\.\d{1,2})?)', caseSensitive: false),
    RegExp(r'(?:by|of|for|amt|amount)\s*(?:rs\.?|inr\.?|₹)?\s*([\d,]+(?:\.\d{1,2})?)', caseSensitive: false),

    // ATM/Transaction amounts
    RegExp(r'amt\s*(?:rs\.?|inr\.?|₹)?\s*([\d,]+(?:\.\d{1,2})?)', caseSensitive: false),
    RegExp(r'txn\s+amt\s*(?:rs\.?|inr\.?|₹)?\s*([\d,]+(?:\.\d{1,2})?)', caseSensitive: false),

    // UPI specific patterns
    RegExp(r'(?:₹|rs\.?)\s*([\d,]+(?:\.\d{1,2})?)\s*(?:has been|is|was)', caseSensitive: false),

    // Reference number + amount
    RegExp(r'Ref\s+No\.?\s*\d+.*?(?:rs\.?|inr\.?|₹)\s*([\d,]+(?:\.\d{1,2})?)', caseSensitive: false),
    RegExp(r'UTR\.?\s*\d+.*?(?:rs\.?|inr\.?|₹)\s*([\d,]+(?:\.\d{1,2})?)', caseSensitive: false),
  ];

  static final Map<String, List<RegExp>> _transactionPatterns = {
    'debit': [
      // Primary debit keywords
      RegExp(r'\b(?:debited|withdrawn|deducted|charged|spent|paid)\b.*?(?:\b(?:rs\.?|inr\.?|₹)\b|\d)', caseSensitive: false),

      // Transfer/Payment
      RegExp(r'\b(?:sent|transfer|trf|paid to|payment to|transferred to)\b.*?(?:\b(?:rs\.?|inr\.?|₹)\b|\d)', caseSensitive: false),

      // Card transactions
      RegExp(r'\b(?:atm|pos|swipe|tap|contactless)\b.*?\b(?:debited|deducted|charged|withdrawn)\b.*?(?:\b(?:rs\.?|inr\.?|₹)\b|\d)', caseSensitive: false),

      // UPI transactions
      RegExp(r'\b(?:upi|paytm|gpay|phonepe|amazonpay|bhim)\b.*?(?:paid|sent|debited).*?(?:\b(?:rs\.?|inr\.?|₹)\b|\d)', caseSensitive: false),

      // Bank transfers
      RegExp(r'\b(?:neft|rtgs|imps|fund transfer)\b.*?(?:\b(?:rs\.?|inr\.?|₹)\b|\d)', caseSensitive: false),
    ],
    'credit': [
      // Primary credit keywords
      RegExp(r'\b(?:credited|received|deposited|added|refunded|reversal)\b.*?(?:\b(?:rs\.?|inr\.?|₹)\b|\d)', caseSensitive: false),

      // Income
      RegExp(r'\b(?:salary|stipend|allowance|pension|income|wage|remittance)\b.*?(?:\b(?:rs\.?|inr\.?|₹)\b|\d)', caseSensitive: false),

      // Deposits
      RegExp(r'\b(?:deposit|cash deposit|cheque deposit)\b.*?(?:\b(?:rs\.?|inr\.?|₹)\b|\d)', caseSensitive: false),

      // Refunds
      RegExp(r'\b(?:refund|reversal|credit|adjustment|credited back)\b.*?(?:\b(?:rs\.?|inr\.?|₹)\b|\d)', caseSensitive: false),

      // Transfers received
      RegExp(r'\b(?:received from|transfer from|credited by|credited from)\b.*?(?:\b(?:rs\.?|inr\.?|₹)\b|\d)', caseSensitive: false),

      // UPI received
      RegExp(r'\b(?:upi credit|upi received|payment received|credited via)\b.*?(?:\b(?:rs\.?|inr\.?|₹)\b|\d)', caseSensitive: false),
    ],
  };

  static final Map<String, List<RegExp>> _merchantPatterns = {
    'UPI': [
      // Name-based patterns (prioritize over UPI IDs)
      RegExp(
  r'sent\s+(?:rs\.?|₹)?[\d,\.]+\s+(?:through\s+\S+\s+)?to\s+([A-Z0-9._-]+@[A-Z0-9.-]+)',
  caseSensitive: false),
      RegExp(
  r'(?:to|from|paid to|sent to|received from)\s+([A-Z][A-Z\s&.-]{2,50}?)(?:\s*\(|,|\s+via|[\s\.\-]+Ref|\s+on|\s*$)',
  caseSensitive: false,
),
      RegExp(
  r'(?:to|from)\s+([A-Z][A-Z\s&.-]{2,40})',
  caseSensitive: false,
),

      // UPI app specific
      RegExp(r'Paid\s+₹[\d,]+\s+to\s+([A-Z][A-Z\s&.-]{2,30}?)(?:\s+via|\s+on)?\s*(?:GPay|Google Pay|Paytm|PhonePe)', caseSensitive: false),

      // UPI ID fallback
      RegExp(r'(?:to|from)\s+([A-Z0-9._-]+@[A-Z0-9.-]+)', caseSensitive: false),
    ],
    
       'CARD': [
  // 🔥 Most specific → highest priority: Merchant before "credited" keyword
  RegExp(
    r';\s*([A-Z][A-Za-z0-9\s&.-]{2,40}?)\s+credited',
    caseSensitive: false,
  ),

  // Merchant before "debited" keyword
  RegExp(
    r';\s*([A-Z][A-Za-z0-9\s&.-]{2,40}?)\s+debited',
    caseSensitive: false,
  ),

  // Generic merchant before transaction keywords
  RegExp(
    r'([A-Z][A-Za-z0-9\s&.-]{2,40}?)\s+(?:credited|debited)',
    caseSensitive: false,
  ),

  RegExp(
  r'on\s+([A-Za-z][A-Za-z0-9\s&.-]{2,50}?)(?:\s+is|\s*$)',
  caseSensitive: false,
),

  // 🔥 Prevent Rs being captured
  RegExp(
    r'(?:at|to|on)\s+(?!rs\.?|₹)([A-Za-z][A-Za-z0-9\s&.-]{2,40}?)(?:\s+on|\s+card|\s+atm|\s+pos|\s+is|\s*$)',
    caseSensitive: false,
  ),

  RegExp(
    r'([A-Z][A-Za-z0-9\s&.-]{2,40}?)(?:\s+PAYMENT|\s+PURCHASE|\s+TXN)',
    caseSensitive: false,
  ),
  RegExp(
  r'(?:VIN|BIL)\*([A-Za-z0-9\s&.-]{3,40})',
  caseSensitive: false,
),

],
    'BANK_TRANSFER': [
      RegExp(r'(?:to|from|transfer to)\s+([A-Z][A-Z0-9\s&.-]{2,30}?)(?:\s+a/c|\s+account|\s+Ref)', caseSensitive: false),
      RegExp(r'(?:neft|rtgs|imps)\s+(?:to|from)\s+([A-Z][A-Z0-9\s&.-]{2,30}?)', caseSensitive: false),
    ],
  };
static String _detectBank(String body, {String sender = ''}) {
  if (sender.isEmpty) return 'UNKNOWN';

  final upper = sender.toUpperCase();
  
  if (upper.contains('CENTBK') || upper.contains('CBOI'))
  return 'CENTRAL';

  if (upper.contains('ICICI')) return 'ICICI';
  if (upper.contains('HDFC')) return 'HDFC';
  if (upper.contains('SBI')) return 'SBI';
  if (upper.contains('AXIS')) return 'AXIS';
  if (upper.contains('KOTAK')) return 'KOTAK';
  if (upper.contains('CANBNK') || upper.contains('CANARA')) return 'CANARA';
  if (upper.contains('PNB')) return 'PNB';
  if (upper.contains('IDFC')) return 'IDFC';
  if (upper.contains('BOB')) return 'BOB';
  if (upper.contains('UNION')) return 'UNION';
  if (upper.contains('YES')) return 'YES';
  if (upper.contains('RBL')) return 'RBL';
  if (upper.contains('FED')) return 'FEDERAL';
  if (upper.contains('IDBI')) return 'IDBI';
  if (upper.contains('INDUS')) return 'INDUS';

  // ✅ ADD THIS (SLICE sender pattern)
  if (upper.contains('SLC') || upper.contains('SLICE')) return 'SLICE';

  // ===== 2. BODY MATCH (VERY IMPORTANT) =====
 
  return 'UNKNOWN';
}
  /// Validate SBI messages - SBI only sends debit SMS in a specific format:
  /// "Dear UPI user A/C X#### debited by [amount] on date [date] trf to [merchant] Refno [ref]...-SBI"
  static bool _isGenuineSbiTransaction(String body) {
    final sbiDebitPattern = RegExp(
      r'(?:Dear\s+UPI\s+user\s+)?A/C\s+\w+\s+debited\s+by\s+[\d,.]+\s+on\s+date\s+\w+\s+trf\s+to\s+.+\s+Refno\s+\d+',
      caseSensitive: false,
    );
    return sbiDebitPattern.hasMatch(body);
  }

  static double? _extractAmount(String body) {
    for (final pattern in _amountPatterns) {
      final match = pattern.firstMatch(body);
      if (match != null && match.groupCount >= 1) {
        final amountStr = match.group(1)?.replaceAll(',', '').replaceAll(' ', '');
        if (amountStr != null) {
          final amount = double.tryParse(amountStr);
          if (amount != null && amount > 0) {
            return amount;
          }
        }
      }
    }
    return null;
  }

  /// RBI mandates bank transaction SMS must contain:
  /// 1. A currency indicator (₹, Rs, INR)
  /// 2. A transaction verb (debited, credited, etc.)
  /// This filters out loyalty points ("crowns credited"), promo amounts, etc.
  static bool _hasTransactionSignature(String body) {
    final hasCurrency = RegExp(
      r'(?:₹|\brs\.?\s*|\binr\.?\s*)\d',
      caseSensitive: false,
    ).hasMatch(body);
    final hasVerb = RegExp(
      r'\b(?:debited|credited|debit|credit|withdrawn|deducted|deposited|refunded|transferred|received|sent|paid)\b',
      caseSensitive: false,
    ).hasMatch(body);
    return hasCurrency && hasVerb;
  }

  static String? _detectTransactionType(String body) {
    final lower = body.toLowerCase();

    // Hard exclusion for collect/request flows (authorization pending)
    for (final pattern in _pendingRequestPatterns) {
      if (pattern.hasMatch(body)) {
        return 'excluded';
      }
    }

    // Check for REVOKED autopay FIRST (e.g. ICICI mandate revoked SMS)
    if (_revokedAutopayPattern.hasMatch(body)) {
      developer.log('$_logTag Detected revoked autopay mandate');
      return 'autopay_revoked';
    }

    // Check for autopay REMINDER (future debit notification)
    if (_autopayReminderPattern.hasMatch(body)) {
      developer.log('$_logTag Detected autopay reminder');
      return 'autopay_reminder';
    }

    // Check for genuine autopay/recurring payment messages
    if (isAutopayMessage(body)) {
      developer.log('$_logTag Detected autopay/recurring message');
      return 'autopay';
    }

    // Then check for exclusion patterns
    // Then check for exclusion patterns
    // Strict exclusion for OTP messages
// 1️⃣ Strict OTP exclusion
    if (RegExp(r'\b(?:otp|one.*time.*password|verification.*code)\b',
        caseSensitive: false).hasMatch(body)) {
      return 'excluded';
    }

    // 2️⃣ Strict promo/spam exclusion
    for (final pattern in _spamPromoFraudPatterns) {
      if (pattern.hasMatch(body)) {
        return 'excluded';
      }
    }
    
    // 3️⃣ Soft exclusions (only if no transaction signature)
    for (final pattern in _excludePatterns) {
      if (pattern.hasMatch(body)) {
        if (!_hasTransactionSignature(body)) {
          return 'excluded';
        }
      }
    }

    // ── Explicit keyword priority ──
    // Bank SMS unambiguously says "credited" or "debited" — honour that
    // before fuzzy pattern matching which can mis-order NEFT/RTGS/IMPS.
    final hasExplicitCredit = RegExp(
  r'\bcredited\b.*?(?:rs\.?|inr\.?|₹|\d)',
  caseSensitive: false,
).hasMatch(body);
    final hasExplicitDebit = RegExp(
      r'\b(?:debited|debit)\b.*?(?:rs\.?|inr\.?|₹|\d)',
      caseSensitive: false,
    ).hasMatch(body);

    // If only one keyword is present, use it directly
    if (hasExplicitCredit && !hasExplicitDebit) return 'credit';
    if (hasExplicitDebit && !hasExplicitCredit) return 'debit';

    // Check for debit patterns
    for (final pattern in _transactionPatterns['debit']!) {
      if (pattern.hasMatch(body)) {
        return 'debit';
      }
    }

    // Check for credit patterns
    for (final pattern in _transactionPatterns['credit']!) {
      if (pattern.hasMatch(body)) {
        return 'credit';
      }
    }
    // Card transaction → always debit
if (lower.contains('card') && lower.contains('transaction')) {
  return 'debit';
}
    

    // Fallback with amount check
    if (_extractAmount(body) != null) {
      if (lower.contains('sent') || lower.contains('paid') || lower.contains('withdrawn')) {
        return 'debit';
      }
      if (lower.contains('received') || lower.contains('deposited') || lower.contains('salary')) {
        return 'credit';
      }
    }

    return 'other';
  }

  static String? _extractMerchant(String body, String transactionType) {
    final lower = body.toLowerCase();

    // Try UPI patterns
    if (lower.contains('upi') || lower.contains('vpa') || lower.contains('@')) {
      for (final pattern in _merchantPatterns['UPI']!) {
        final match = pattern.firstMatch(body);
        if (match != null && match.groupCount >= 1) {
          final merchant = match.group(1)?.trim();
          if (merchant != null && merchant.length >= 2 && !_isCurrencyOrAmount(merchant)) {
            if (_looksLikeAccountMask(merchant)) continue;
            if (_isUpiId(merchant)) {
              final name = _extractNameFromUpiId(merchant);
              if (name != null && name.length >= 2) return name;
              continue;
            }
            return merchant;
          }
        }
      }
    }

    // Try card patterns
    if (lower.contains('card') || lower.contains('atm') || lower.contains('pos')) {
      for (final pattern in _merchantPatterns['CARD']!) {
        final match = pattern.firstMatch(body);
        if (match != null && match.groupCount >= 1) {
          final merchant = match.group(1)?.trim();
          if (merchant != null && merchant.length >= 2 && !_isCurrencyOrAmount(merchant)) {
            if (_looksLikeAccountMask(merchant)) continue;
            return merchant;
          }
        }
      }
    }

    // Try bank transfer patterns
    for (final pattern in _merchantPatterns['BANK_TRANSFER']!) {
      final match = pattern.firstMatch(body);
      if (match != null && match.groupCount >= 1) {
        final merchant = match.group(1)?.trim();
        if (merchant != null && merchant.length >= 2 && !_isCurrencyOrAmount(merchant)) {
          if (_looksLikeAccountMask(merchant)) continue;
          return merchant;
        }
      }
    }

    // Generic fallback: Try to match merchant names before "credited" or "debited"
    final genericPatterns = [
      RegExp(r';\s*([A-Z][A-Za-z0-9\s&.-]{2,40}?)\s+credited', caseSensitive: false),
      RegExp(r';\s*([A-Z][A-Za-z0-9\s&.-]{2,40}?)\s+debited', caseSensitive: false),
      RegExp(r'([A-Z][A-Za-z0-9\s&.-]{2,40}?)\s+(?:credited|debited)', caseSensitive: false),
    ];

    for (final pattern in genericPatterns) {
      final match = pattern.firstMatch(body);
      if (match != null && match.groupCount >= 1) {
        final merchant = match.group(1)?.trim();
        if (merchant != null && merchant.length >= 2 && !_isCurrencyOrAmount(merchant)) {
          if (_looksLikeAccountMask(merchant)) continue;
          return merchant;
        }
      }
    }

    return null;
  }

  static bool _isCurrencyOrAmount(String text) {
    final currencySymbols = ['rs', 'inr', '₹', 'rs.', 'inr.'];
    final lower = text.toLowerCase().trim();
    if (currencySymbols.contains(lower)) return true;
    return RegExp(r'^[\d,.\s]+\$').hasMatch(text);
  }

  static bool _looksLikeAccountMask(String text) {
    final value = text.trim().toLowerCase();
    return RegExp(r'(?:\ba/c\b|\bacct\b|\baccount\b|x{2,}|\*{2,}|\d{4,})').hasMatch(value);
  }

  static bool _isUpiId(String text) {
    return RegExp(r'.*@.*\..*', caseSensitive: false).hasMatch(text) ||
           text.toLowerCase().contains('@ybl') ||
           text.toLowerCase().contains('@paytm') ||
           text.toLowerCase().contains('@icici');
  }

  static String? _extractNameFromUpiId(String upiId) {
    try {
      final atIndex = upiId.indexOf('@');
      if (atIndex == -1) return null;

      final namePart = upiId.substring(0, atIndex).toLowerCase();
      if (namePart.length < 3 || RegExp(r'^\d+\$').hasMatch(namePart)) return null;

      String name = namePart.replaceAll(RegExp(r'[._-]'), ' ');
      final words = name.split(' ').where((word) => word.length > 1).toList();
      if (words.isEmpty) return null;

      return words.map((word) {
        if (word.isEmpty) return '';
        return word[0].toUpperCase() + word.substring(1).toLowerCase();
      }).join(' ');
    } catch (e) {
      return null;
    }
  }

  /// Extract merchant name specifically from autopay/mandate SMS messages.
  /// Handles ICICI PAID format: "towards [MERCHANT] for MERCHANTMANDATE/UPI Mandate AutoPay"
  /// Handles ICICI REVOKED format: "revoked towards [MERCHANT] for Rs"
  /// Handles UPI AutoPay format: "UPI AutoPay for [MERCHANT]"
  static String? _extractAutopayMerchant(String body) {
    // UPI AutoPay format: "UPI AutoPay for Spotify India debit"
    final upiAutopayPattern = RegExp(
      r'upi\s+autopay\s+for\s+([A-Za-z][A-Za-z0-9\s&.\-,]{1,40}?)\s+(?:debit|credit)',
      caseSensitive: false,
    );
    final upiAutopayMatch = upiAutopayPattern.firstMatch(body);
    if (upiAutopayMatch != null) return upiAutopayMatch.group(1)?.trim();

    // PAID autopay: towards [MERCHANT] for MERCHANTMANDATE/UPI Mandate AutoPay
    final paidPattern = RegExp(
      r'towards\s+([A-Za-z][A-Za-z0-9\s&.\-,]{1,40}?)\s+for\s+(?:MERCHANTMANDATE|Mandate)\s+AutoPay',
      caseSensitive: false,
    );
    final paidMatch = paidPattern.firstMatch(body);
    if (paidMatch != null) return paidMatch.group(1)?.trim();

    // REVOKED: revoked towards [MERCHANT] for Rs / ₹
    final revokedPattern = RegExp(
      r'revoked\s+towards\s+([A-Za-z][A-Za-z0-9\s&.\-,]{1,40}?)\s+for\s+(?:Rs|₹)',
      caseSensitive: false,
    );
    final revokedMatch = revokedPattern.firstMatch(body);
    if (revokedMatch != null) return revokedMatch.group(1)?.trim();

    return null;
  }

  static String _cleanMerchantName(String? merchant) {
    if (merchant == null) return 'Unknown';

    var cleaned = merchant
        .replaceAll(RegExp(r'\s+', multiLine: true), ' ')
        .replaceAll(RegExp(r'\s*(?:UPI|Ref|on|at|card|atm|pos|VPA|credited|debited)\$', caseSensitive: false), '')
        .trim();
        cleaned = cleaned.replaceAll(
  RegExp(r'^(mr|ms|mrs)\s+', caseSensitive: false),
  '',
);

    cleaned = cleaned.replaceAll(RegExp(r'@[\w.-]+\.[\w.-]+.*\$', caseSensitive: false), '').trim();
    cleaned = cleaned.replaceAll(
  RegExp(r'\b(upi|ref|via|on|at|card|atm|pos)\b', caseSensitive: false),
  '',
).trim();

    if (cleaned.isNotEmpty) {
      cleaned = cleaned.split(' ').map((word) {
        if (word.isNotEmpty) {
          return word[0].toUpperCase() + word.substring(1).toLowerCase();
        }
        return word;
      }).join(' ');
    }

    return cleaned.length >= 2 ? cleaned : 'Unknown';
  }

  /// Extract masked account number from SMS (e.g. XX1234, ****5678, a/c 1234)
  static String? _extractAccountNumber(String body) {
  final patterns = [
    RegExp(r'(?:a/c|ac|acct|account)\s*(?:no\.?)?\s*[xX*]*[-:]?\s*(\d{3,6})', caseSensitive: false),
    RegExp(r'[xX*]{2,}[-:]?(\d{3,6})'),
    RegExp(r'(?:ending|ends)\s*(?:with|in)\s*(\d{3,6})', caseSensitive: false),
    RegExp(r'card\s*(?:ending|ends)?\s*[xX*]*[-:]?(\d{3,6})', caseSensitive: false),

    // NEW 👇
    RegExp(r'\bA/C\s*[xX*]*[-:]?(\d{3,6})', caseSensitive: false),
    RegExp(r'\bAcct\s*[xX*]*[-:]?(\d{3,6})', caseSensitive: false),
  ];

  for (final pattern in patterns) {
    final match = pattern.firstMatch(body);
    if (match != null && match.groupCount >= 1) {
      return match.group(1);
    }
  }
  return null;
}

static String? _extractMerchantId(String body) {
  final patterns = [
    RegExp(r'\b([A-Z0-9._-]+@[A-Z0-9.-]+)\b', caseSensitive: false), // UPI ID
    RegExp(r'(?:merchant\s*id[:\-]?\s*)([A-Za-z0-9]+)', caseSensitive: false),
    RegExp(r'(?:mid[:\-]?\s*)([A-Za-z0-9]+)', caseSensitive: false),
  ];

  for (final pattern in patterns) {
    final match = pattern.firstMatch(body);
    if (match != null) {
      return match.group(1);
    }
  }
  return null;
}

static String _detectPaymentMode(String body) {
  final lower = body.toLowerCase();

  if (lower.contains('upi') || lower.contains('@')) return 'UPI';
  if (lower.contains('card') || lower.contains('pos')) return 'CARD';
  if (lower.contains('atm')) return 'ATM';
  if (lower.contains('neft') || lower.contains('rtgs') || lower.contains('imps')) return 'BANK_TRANSFER';

  return 'UNKNOWN';
}

/// Enhanced SMS parsing — sender-based filtering is the PRIMARY gate.
/// Only SMS from known bank sender IDs are processed as transactions.
static Map<String, dynamic> parseSms(String body, {String sender = ''}) {
  // PRIMARY GATE: Check if sender is a known bank/financial institution
  // If sender info is available and it's NOT a bank sender, reject immediately
  final txnId = EnhancedSmsParser._extractTransactionId(body);
final paymentMode = EnhancedSmsParser._detectPaymentMode(body);
final merchantId = EnhancedSmsParser._extractMerchantId(body);
 final isBank = EnhancedSmsParser.isBankSender(sender);
final hasTxn = EnhancedSmsParser._hasTransactionSignature(body);

// Strict sender gate: if sender is known and not a bank/financial sender,
// treat it as non-transactional regardless of amount/keywords.
if (sender.trim().isNotEmpty && !isBank) {
  developer.log('$_logTag Rejecting: non-bank sender $sender');
  return {'type': 'other'};
}

// Fallback when sender is unavailable (legacy paths)
if (sender.trim().isEmpty && !hasTxn) {
  developer.log('$_logTag Rejecting: no sender & no txn signature');
  return {'type': 'other'};
}

  final type = EnhancedSmsParser._detectTransactionType(body);

  // Early return for excluded/other types - NO LOGGING
  if (type == null || type == 'other' || type == 'excluded') {
    return {'type': type ?? 'other'};
  }

  // For autopay messages, extract amount and bank but don't log as transaction
  if (type == 'autopay') {
    final bank = EnhancedSmsParser._detectBank(body, sender: sender);
    final amount = EnhancedSmsParser._extractAmount(body);
    // Try autopay-specific merchant extraction first (fixes ICICI "towards X for Mandate" format)
    final merchant = EnhancedSmsParser._extractAutopayMerchant(body) ??
                     EnhancedSmsParser._extractMerchant(body, 'debit');
    final cleanedMerchant = EnhancedSmsParser._cleanMerchantName(merchant);
    developer.log('$_logTag \u2699 [AUTOPAY] \u20B9$amount to $cleanedMerchant via $bank');
    return {
      'amount': amount,
      'type': 'autopay',
      'name': cleanedMerchant,
      'bank': bank,
      'availableBalance': EnhancedSmsParser._extractAvailableBalance(body),
       'transactionId': txnId,
  'merchantId': merchantId,
  'paymentMode': paymentMode,
    };
  }

  // For revoked autopay messages — mark vendor as revoked
  if (type == 'autopay_revoked') {
    final bank = EnhancedSmsParser._detectBank(body, sender: sender);
    final amount = EnhancedSmsParser._extractAmount(body);
    final merchant = EnhancedSmsParser._extractAutopayMerchant(body) ??
                     EnhancedSmsParser._extractMerchant(body, 'debit');
    final cleanedMerchant = EnhancedSmsParser._cleanMerchantName(merchant);
    developer.log('$_logTag \u274C [AUTOPAY_REVOKED] \u20B9$amount from $cleanedMerchant via $bank');
    return {
      'amount': amount,
      'type': 'autopay_revoked',
      'name': cleanedMerchant,
      'bank': bank,
       'transactionId': txnId,
  'merchantId': merchantId,
  'paymentMode': paymentMode,
    };
  }

  // For autopay reminder messages — keep separately from active autopays
  if (type == 'autopay_reminder') {
    final bank = EnhancedSmsParser._detectBank(body, sender: sender);
    final amount = EnhancedSmsParser._extractAmount(body);
    final merchant = EnhancedSmsParser._extractAutopayMerchant(body) ??
                     EnhancedSmsParser._extractMerchant(body, 'debit');
    final cleanedMerchant = EnhancedSmsParser._cleanMerchantName(merchant);
    developer.log('$_logTag 🔔 [AUTOPAY_REMINDER] ₹$amount for $cleanedMerchant via $bank');
    return {
      'amount': amount,
      'type': 'autopay_reminder',
      'name': cleanedMerchant,
      'bank': bank,
       'transactionId': txnId,
  'merchantId': merchantId,
  'paymentMode': paymentMode,
    };
  }

    final bank = EnhancedSmsParser._detectBank(body, sender: sender);

  final amount = EnhancedSmsParser._extractAmount(body);
  final availableBalance =
    EnhancedSmsParser._extractAvailableBalance(body);

  // If no amount found, return early - NO LOGGING
  if (amount == null) {
    return {'type': 'other', 'bank': bank};
  }

  // ONLY proceed with logging for valid debit/credit transactions
  if (type != 'debit' && type != 'credit') {
    return {'type': 'other', 'amount': amount, 'bank': bank};
  }

  final merchant = EnhancedSmsParser._extractMerchant(body, type);
  final cleanedMerchant = EnhancedSmsParser._cleanMerchantName(merchant);
  final accountNumber = EnhancedSmsParser._extractAccountNumber(body);

  // Log ONLY valid transactions
  developer.log('$_logTag ✅ [${type.toUpperCase()}] ₹$amount from $cleanedMerchant via $bank (a/c: ${accountNumber ?? "N/A"})');

  return {
  'amount': amount,
  'type': type,
  'name': cleanedMerchant,
  'bank': bank,
  'accountNumber': accountNumber,
  'availableBalance': availableBalance, // 👈 NEW
  // NEW FIELDS 🔥
  'transactionId': txnId,
  'merchantId': merchantId,
  'paymentMode': paymentMode,
  
};
}

static String? _extractTransactionId(String body) {
  final patterns = [
    RegExp(r'(?:Ref(?:erence)?\s*(?:No\.?|Number)?[:\-]?\s*)(\d{6,})', caseSensitive: false),
    RegExp(r'(?:UTR\.?\s*[:\-]?\s*)(\d{6,})', caseSensitive: false),
    RegExp(r'(?:Txn(?:\s*ID)?[:\-]?\s*)([A-Za-z0-9]{6,})', caseSensitive: false),
    RegExp(r'(?:transaction\s*id[:\-]?\s*)([A-Za-z0-9]{6,})', caseSensitive: false),
    RegExp(r'\b(?!\d{10}$)(\d{11,})\b') // avoid 10-digit phone numbers // fallback long numeric
  ];

  for (final pattern in patterns) {
    final match = pattern.firstMatch(body);
    if (match != null && match.groupCount >= 1) {
      return match.group(1);
    }
  }
  return null;
}

/// Legacy function for backward compatibility
Map<String, dynamic> parseSmsLegacy(String body) {
  return parseSms(body, sender: '');
}
}
/// SMS Monitoring Service - Works in both foreground and background
class SmsMonitoringService {
  static const String _logTag = '[SMS_MONITOR]';
  static SmsMonitoringService? _instance;

  factory SmsMonitoringService() {
    _instance ??= SmsMonitoringService._internal();
    return _instance!;
  }

  SmsMonitoringService._internal();

  /// Process SMS - ONLY logs debit/credit transactions
  Future<Map<String, dynamic>> processSms({
    required String body,
    required String sender,
    required DateTime timestamp,
    bool isBackground = false,
  }) async {
    if (body.trim().isEmpty) {
      return {'type': 'empty'};
    }

    try {
      final parsed = EnhancedSmsParser.parseSms(body, sender: sender);

      // ONLY log if it's a valid transaction (logging already done in parseSms)
      if (parsed['type'] == 'credit' || parsed['type'] == 'debit') {
        final mode = isBackground ? 'BACKGROUND' : 'FOREGROUND';
        developer.log('\$_logTag [\$mode] Transaction from \$sender at \${timestamp.toIso8601String()}');
      }

      return parsed;
    } catch (e, stackTrace) {
      developer.log('\$_logTag ERROR: \$e');
      developer.log('\$_logTag Stack: \$stackTrace');
      return {'type': 'error', 'error': e.toString()};
    }
  }

  /// Process multiple SMS - ONLY logs valid transactions
  Future<List<Map<String, dynamic>>> processSmsBatch({
    required List<Map<String, dynamic>> smsList,
    bool isBackground = false,
  }) async {
    final results = <Map<String, dynamic>>[];

    for (final sms in smsList) {
      final result = await processSms(
        body: sms['body'] ?? '',
        sender: sms['sender'] ?? '',
        timestamp: sms['timestamp'] ?? DateTime.now(),
        isBackground: isBackground,
      );
      results.add(result);
    }

    final validTransactions = results.where((r) =>
      r['type'] == 'credit' || r['type'] == 'debit'
    ).length;

    if (validTransactions > 0) {
      final mode = isBackground ? 'BACKGROUND' : 'FOREGROUND';
      developer.log('\$_logTag [\$mode] Batch: \$validTransactions valid transactions');
    }

    return results;
  }

  /// Get processing stats
  Map<String, dynamic> getProcessingStats() {
    return {
      'parser_version': '2.1',
      'supported_banks': EnhancedSmsParser._bankPatterns.length,
      'supported_institutions': EnhancedSmsParser._bankPatterns.length,
    };
  }
}

/// Backward-compatible top-level parser function used across screens/services.
Map<String, dynamic> parseSms(String body, {String sender = ''}) {
  return EnhancedSmsParser.parseSms(body, sender: sender);
}

void main() {
  final testCases = SmsParserTestCases.flattened;
  print("Testing SMS Parser Name Extraction:");
  print("=" * 50);


  for (final sms in testCases) {
  final result = EnhancedSmsParser.parseSms(
    sms["body"]!,      // ✅ body is String
    sender: sms["sender"]!,  // ✅ sender is String
  );

  print("Sender: ${sms["sender"]}");
  print("Bank Group: ${sms["bankGroup"]}");
  print("SMS: ${sms["body"]}");
  print("Parsed Name: ${result['name']}");
  print("Amount: ${result['amount']}");
  print("Type: ${result['type']}");
  print("Bank: ${result['bank']}");
  print("transactionId: ${result['transactionId']}");
  print("mechant id: ${result['merchantId']}");
  print("payment Mode: ${result['paymentMode']}");
  
 
  print("Available Balance: ${result['availableBalance']}");
  print("-" * 40);
}
}
