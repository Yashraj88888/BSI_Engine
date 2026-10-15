import 'package:permission_handler/permission_handler.dart';
import 'package:flutter/services.dart';
import 'models.dart';
import 'sms_parser.dart';

class SmsService {
  static const _channel = MethodChannel('com.bsi.bsi_mobile/sms');

  Future<List<Transaction>> readTransactions() async {
    final permission = await Permission.sms.request();
    if (!permission.isGranted) throw Exception('SMS permission is required to read bank messages.');
    final messages = await _channel.invokeListMethod<Map<Object?, Object?>>('readInbox') ?? [];
    return messages.map((message) {
      final values = Map<String, dynamic>.from(message);
      return SmsParser.parse(body: values['body'] as String? ?? '', sender: values['address'] as String?, timestamp: DateTime.fromMillisecondsSinceEpoch(values['date'] as int? ?? DateTime.now().millisecondsSinceEpoch));
    }).whereType<Transaction>().toList();
  }
}
