import 'package:hive/hive.dart';

part 'sms_model.g.dart';

@HiveType(typeId: 0)
class SmsModel extends HiveObject {
  @HiveField(0)
  String sender;

  @HiveField(1)
  String body;

  @HiveField(2)
  DateTime receivedAt;

  @HiveField(3)
  double? amount;

  @HiveField(4)
  String? type;

  @HiveField(5)
  String? tag;

  @HiveField(6)
  String? bank;

  @HiveField(8)
  double? availableBalance;

  @HiveField(7)
  List<String>? splitIds;

  @HiveField(9)
  double? legacyAmount;

  @HiveField(10)
  String? splitStatus;

  @HiveField(11)
  bool includeInAnalysis;

  @HiveField(12)
  String? transactionId;

  @HiveField(13)
  String? merchantId;

  @HiveField(14)
  String? paymentMode;

  SmsModel({
    required this.sender,
    required this.body,
    required this.receivedAt,
    this.amount,
    this.type,
    this.tag,
    this.bank,
    this.availableBalance,
    this.splitIds,
    this.legacyAmount,
    this.splitStatus,
    this.includeInAnalysis = true,
    this.transactionId,
    this.merchantId,
    this.paymentMode,
  });

  SmsModel copyWith({
    String? sender,
    String? body,
    DateTime? receivedAt,
    double? amount,
    String? type,
    String? tag,
    String? bank,
    double? availableBalance,
    List<String>? splitIds,
    double? legacyAmount,
    String? splitStatus,
    bool? includeInAnalysis,
    String? transactionId,
    String? merchantId,
    String? paymentMode,
  }) {
    return SmsModel(
      sender: sender ?? this.sender,
      body: body ?? this.body,
      receivedAt: receivedAt ?? this.receivedAt,
      amount: amount ?? this.amount,
      type: type ?? this.type,
      tag: tag ?? this.tag,
      bank: bank ?? this.bank,
      availableBalance: availableBalance ?? this.availableBalance,
      legacyAmount: legacyAmount ?? this.legacyAmount,
      splitStatus: splitStatus ?? this.splitStatus,
      includeInAnalysis: includeInAnalysis ?? this.includeInAnalysis,
      transactionId: transactionId ?? this.transactionId,
      merchantId: merchantId ?? this.merchantId,
      paymentMode: paymentMode ?? this.paymentMode,
    )..splitIds = splitIds ?? this.splitIds;
  }
}
