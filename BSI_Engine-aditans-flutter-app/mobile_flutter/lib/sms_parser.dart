import 'models.dart';

class SmsParser {
  static final _amount = RegExp(r'(?:rs\.?|inr|₹)\s*([0-9][0-9,]*\.?[0-9]{0,2})', caseSensitive: false);
  static final _vendor = RegExp(r'(?:to|from|for|at)\s+([A-Za-z0-9][A-Za-z0-9 &.\-]{1,40}?)(?:\s+(?:on|via|for|ref|txn|upi|a/c|available|avl)|[.;,]|$)', caseSensitive: false);
  static final _date = RegExp(r'(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})');

  static Transaction? parse({required String body, String? sender, DateTime? timestamp, String? category}) {
    final amountMatch = _amount.firstMatch(body);
    final amount = double.tryParse(amountMatch?.group(1)?.replaceAll(',', '') ?? '');
    final isCredit = RegExp(r'credited|received|refund|reversal|added', caseSensitive: false).hasMatch(body);
    final isDebit = RegExp(r'debited|paid|sent|deducted|charged|withdrawn', caseSensitive: false).hasMatch(body);
    final excluded = RegExp(r'otp|failed|declined|pending|request|collect|cashback|offer|reminder|due', caseSensitive: false).hasMatch(body);
    if (amount == null || amount <= 0 || (!isCredit && !isDebit) || excluded) return null;

    final vendor = _vendor.firstMatch(body)?.group(1)?.trim() ?? 'Unknown';
    final channelMatch = RegExp(r'\b(upi|card|netbanking|wallet|cash|imps|atm)\b', caseSensitive: false).firstMatch(body);
    final rawChannel = channelMatch?.group(1)?.toUpperCase() ?? 'UPI';
    final channel = rawChannel == 'IMPS' || rawChannel == 'ATM' ? 'NETBANKING' : rawChannel;
    final parsedDate = _date.firstMatch(body)?.group(1);
    final parsedTimestamp = parsedDate == null ? timestamp ?? DateTime.now() : _parseDate(parsedDate, timestamp ?? DateTime.now());
    return Transaction(timestamp: parsedTimestamp, amount: amount, vendor: vendor, channel: channel, category: category ?? _category(vendor), isCredit: isCredit, sender: sender, rawSms: body);
  }

  static DateTime _parseDate(String value, DateTime fallback) {
    final pieces = value.split(RegExp(r'[-/]')).map(int.tryParse).toList();
    if (pieces.length != 3 || pieces.any((part) => part == null)) return fallback;
    final year = pieces[2]! < 100 ? 2000 + pieces[2]! : pieces[2]!;
    return DateTime(year, pieces[1]!, pieces[0]!, fallback.hour, fallback.minute);
  }

  static String _category(String vendor) {
    final value = vendor.toLowerCase();
    if (RegExp(r'food|cafe|restaurant|swiggy|zomato').hasMatch(value)) return 'Food';
    if (RegExp(r'mart|grocery|supermarket').hasMatch(value)) return 'Groceries';
    if (RegExp(r'uber|ola|metro|transport').hasMatch(value)) return 'Transport';
    if (RegExp(r'electric|water|gas|recharge').hasMatch(value)) return 'Utilities';
    return 'Misc';
  }
}
