/// Hardware Keystore Key Management (§3.1)
///
/// Generates a 256-bit AES encryption passphrase on first launch and
/// stores it securely in Android Keystore / iOS Keychain via
/// [FlutterSecureStorage].  The key is used as the SQLCipher database
/// passphrase so raw financial data is encrypted at rest.

import 'dart:convert';
import 'dart:math';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

class SecureKeyService {
  static const _storage = FlutterSecureStorage(
    aOptions: AndroidOptions(encryptedSharedPreferences: true),
  );
  static const _keyName = 'bsi_sqlcipher_db_key_v1';

  /// Retrieves the existing AES encryption key or creates a
  /// cryptographically secure 256-bit (32-byte) key.
  static Future<String> getDatabasePassphrase() async {
    String? key = await _storage.read(key: _keyName);
    if (key == null || key.isEmpty) {
      final random = Random.secure();
      final values = List<int>.generate(32, (_) => random.nextInt(256));
      key = base64Url.encode(values);
      await _storage.write(key: _keyName, value: key);
    }
    return key;
  }

  /// Deletes the stored key (for testing / account wipe only).
  static Future<void> deleteKey() async {
    await _storage.delete(key: _keyName);
  }
}
