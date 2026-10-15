/// Indian Banking SMS Regex Parser (§4.2)
///
/// Heuristic parser for transaction SMS from Indian banks and UPI apps:
/// HDFC, SBI, ICICI, Axis, Paytm, GPay, PhonePe.
///
/// Extracts: amount, vendor, channel (UPI/CARD/NETBANKING/WALLET),
/// and credit/debit direction from raw SMS body text.

import 'models/transaction.dart';

class BankSmsParser {
  // ── Amount patterns ─────────────────────────────────────────────
  // Matches: "INR 5,000.00", "Rs. 2500", "debited by 1,234.56",
  //          "spent 999", "paid Rs.450"
  static final RegExp _amountRegex = RegExp(
    r'(?:INR|Rs\.?|debited by|spent|paid)\s*([0-9,]+(?:\.[0-9]{2})?)',
    caseSensitive: false,
  );

  // ── Vendor / Merchant extraction ────────────────────────────────
  // Captures merchant after "at", "to", "towards", "vpa", "info:"
  static final RegExp _vendorRegex = RegExp(
    r'(?:at|to|towards|vpa|info)\s+([A-Za-z0-9\s\.@_-]+?)(?:\s+on|\s+ref|\s+avail|\s+balance|\s+bal|\.|$)',
    caseSensitive: false,
  );

  // ── Credit indicators ──────────────────────────────────────────
  static final RegExp _creditRegex = RegExp(
    r'(?:credited|deposited|received|refund)',
    caseSensitive: false,
  );

  /// Attempt to parse a single SMS body into a [TransactionTx].
  ///
  /// Returns `null` when the message does not look like a completed
  /// bank transaction (e.g. OTP, promotional, or non-financial SMS).
  static TransactionTx? parseSms(
    String body,
    DateTime receivedTime,
    String defaultRegion,
  ) {
    // 1. Extract amount
    final amountMatch = _amountRegex.firstMatch(body);
    if (amountMatch == null) return null;

    final rawAmount = amountMatch.group(1)?.replaceAll(',', '') ?? '0';
    final amount = double.tryParse(rawAmount);
    if (amount == null || amount <= 0) return null;

    // 2. Determine credit vs debit
    final isCredit = _creditRegex.hasMatch(body);

    // 3. Extract vendor / merchant
    String vendor = 'Unknown Merchant';
    final vendorMatch = _vendorRegex.firstMatch(body);
    if (vendorMatch != null) {
      vendor = vendorMatch.group(1)?.trim() ?? vendor;
      // Cap at 30 chars to keep hashing deterministic
      if (vendor.length > 30) vendor = vendor.substring(0, 30);
    }

    // 4. Detect payment channel
    String channel = 'UPI'; // default for India
    final lower = body.toLowerCase();
    if (lower.contains('card') || lower.contains('pos')) {
      channel = 'CARD';
    } else if (lower.contains('netbanking') ||
        lower.contains('neft') ||
        lower.contains('rtgs')) {
      channel = 'NETBANKING';
    } else if (lower.contains('wallet')) {
      channel = 'WALLET';
    } else if (lower.contains('cash')) {
      channel = 'CASH';
    }

    return TransactionTx(
      timestamp: receivedTime,
      vendor: vendor,
      amount: amount,
      channel: channel,
      category: isCredit ? 'Income' : 'Misc', // Refined by on-device model
      region: defaultRegion,
      isCredit: isCredit,
      rawSms: body,
    );
  }

  /// Batch-parse a list of SMS messages.
  static List<TransactionTx> parseBatch(
    List<Map<String, dynamic>> messages,
    String defaultRegion,
  ) {
    final results = <TransactionTx>[];
    for (final msg in messages) {
      final body = msg['body'] as String? ?? '';
      final receivedAt = msg['date'] is DateTime
          ? msg['date'] as DateTime
          : DateTime.tryParse(msg['date']?.toString() ?? '') ?? DateTime.now();

      final tx = parseSms(body, receivedAt, defaultRegion);
      if (tx != null) results.add(tx);
    }
    return results;
  }
}
