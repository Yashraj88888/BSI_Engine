/// TransactionTx — local transaction entity (§3.2, §4.2)
///
/// Represents a single financial transaction stored in the encrypted
/// SQLCipher database.  Supports round-tripping via [toMap] / [fromMap]
/// for `sqflite` row serialization.

class TransactionTx {
  final int? id;
  final DateTime timestamp;
  final String vendor;
  final double amount;
  final String channel;
  final String category;
  final String region;
  final bool isCredit;
  final bool isSplit;
  final String? rawSms;
  final bool isAnomaly;

  const TransactionTx({
    this.id,
    required this.timestamp,
    required this.vendor,
    required this.amount,
    required this.channel,
    required this.category,
    required this.region,
    required this.isCredit,
    this.isSplit = false,
    this.rawSms,
    this.isAnomaly = false,
  });

  /// Serialize to a map for SQLite `INSERT`.
  Map<String, dynamic> toMap() => {
        if (id != null) 'id': id,
        'timestamp': timestamp.toIso8601String(),
        'vendor': vendor,
        'amount': amount,
        'channel': channel,
        'category': category,
        'region': region,
        'is_credit': isCredit ? 1 : 0,
        'is_split': isSplit ? 1 : 0,
        'raw_sms': rawSms,
        'is_anomaly': isAnomaly ? 1 : 0,
      };

  /// Deserialize from a SQLite row map.
  factory TransactionTx.fromMap(Map<String, dynamic> map) => TransactionTx(
        id: map['id'] as int?,
        timestamp: DateTime.parse(map['timestamp'] as String),
        vendor: map['vendor'] as String,
        amount: (map['amount'] as num).toDouble(),
        channel: map['channel'] as String,
        category: map['category'] as String,
        region: map['region'] as String,
        isCredit: (map['is_credit'] as int) == 1,
        isSplit: (map['is_split'] as int?) == 1,
        rawSms: map['raw_sms'] as String?,
        isAnomaly: (map['is_anomaly'] as int?) == 1,
      );

  /// Create a copy with modified fields.
  TransactionTx copyWith({
    int? id,
    DateTime? timestamp,
    String? vendor,
    double? amount,
    String? channel,
    String? category,
    String? region,
    bool? isCredit,
    bool? isSplit,
    String? rawSms,
    bool? isAnomaly,
  }) =>
      TransactionTx(
        id: id ?? this.id,
        timestamp: timestamp ?? this.timestamp,
        vendor: vendor ?? this.vendor,
        amount: amount ?? this.amount,
        channel: channel ?? this.channel,
        category: category ?? this.category,
        region: region ?? this.region,
        isCredit: isCredit ?? this.isCredit,
        isSplit: isSplit ?? this.isSplit,
        rawSms: rawSms ?? this.rawSms,
        isAnomaly: isAnomaly ?? this.isAnomaly,
      );

  @override
  String toString() =>
      'TransactionTx(vendor: $vendor, amount: $amount, '
      'channel: $channel, category: $category, '
      'isCredit: $isCredit, ts: ${timestamp.toIso8601String()})';
}
