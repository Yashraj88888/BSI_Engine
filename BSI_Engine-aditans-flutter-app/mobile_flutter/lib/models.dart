class Transaction {
  final DateTime timestamp;
  final double amount;
  final String vendor;
  final String channel;
  final String category;
  final bool isCredit;
  final String? sender;
  final String? rawSms;

  const Transaction({
    required this.timestamp,
    required this.amount,
    required this.vendor,
    required this.channel,
    required this.category,
    required this.isCredit,
    this.sender,
    this.rawSms,
  });

  Map<String, dynamic> toJson() => {
        'ts': timestamp.toIso8601String(),
        'amount': amount,
        'vendor': vendor,
        'channel': channel,
        'category': category,
        'is_credit': isCredit,
      };
}

class LocalInsights {
  final double spend;
  final double income;
  final Map<String, double> categories;
  final List<Transaction> transactions;

  const LocalInsights({required this.spend, required this.income, required this.categories, required this.transactions});
}
