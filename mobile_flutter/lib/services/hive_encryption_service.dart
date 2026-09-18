import 'dart:convert';
import 'dart:typed_data';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:hive/hive.dart';
import '../models/sms_model.dart';

class HiveEncryptionService {
  static const String smsBoxName = 'smsBox';
  static const String _smsKeyStorageName = 'bsi_hive_sms_key_v1';
  static const FlutterSecureStorage _secureStorage = FlutterSecureStorage(aOptions: AndroidOptions(encryptedSharedPreferences: true));

  static Future<Box<SmsModel>> ensureEncryptedSmsBoxOpen() async {
    if (Hive.isBoxOpen(smsBoxName)) return Hive.box<SmsModel>(smsBoxName);
    return openOrMigrateEncryptedSmsBox();
  }

  static Future<Box<SmsModel>> openOrMigrateEncryptedSmsBox() async {
    final keyInfo = await _getOrCreateSmsEncryptionKey();
    try {
      return await Hive.openBox<SmsModel>(smsBoxName, encryptionCipher: HiveAesCipher(keyInfo.key), crashRecovery: false);
    } on HiveError catch (e) {
      if (!keyInfo.createdNow) throw HiveError('Unable to open encrypted sms box safely. Existing data was not modified. Original error: $e');
      final plain = await Hive.openBox<SmsModel>(smsBoxName, crashRecovery: false);
      final snapshot = Map<dynamic, SmsModel>.from(plain.toMap());
      await plain.close();
      await Hive.deleteBoxFromDisk(smsBoxName);
      final encrypted = await Hive.openBox<SmsModel>(smsBoxName, encryptionCipher: HiveAesCipher(keyInfo.key), crashRecovery: false);
      if (snapshot.isNotEmpty) await encrypted.putAll(snapshot);
      return encrypted;
    }
  }

  static Future<_KeyResult> _getOrCreateSmsEncryptionKey() async {
    final existing = await _secureStorage.read(key: _smsKeyStorageName);
    if (existing != null && existing.isNotEmpty) return _KeyResult(base64Url.decode(existing), false);
    final generated = Hive.generateSecureKey();
    await _secureStorage.write(key: _smsKeyStorageName, value: base64UrlEncode(generated));
    return _KeyResult(generated, true);
  }
}

class _KeyResult {
  final Uint8List key;
  final bool createdNow;
  _KeyResult(List<int> raw, this.createdNow) : key = Uint8List.fromList(raw);
}
