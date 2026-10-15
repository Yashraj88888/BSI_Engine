import 'package:hive/hive.dart';
import '../models/sms_model.dart';
import '../utils/bank_logo_utils.dart';
import '../utils/transaction_link_utils.dart';

class SmsDedupService {
  static String? resolvePrimaryBank() {
    if (!Hive.isBoxOpen('settingsBox')) return null;
    final settings = Hive.box('settingsBox');
    for (final key in ['primary_bank', 'primary_bank_name', 'primaryBank']) {
      final v = settings.get(key);
      if (v is String && v.trim().isNotEmpty) return v.trim();
    }
    return null;
  }

  static bool _isTransaction(SmsModel s) => (s.type == 'credit' || s.type == 'debit') && s.amount != null;
  static String? _fingerprint(SmsModel s) {
    if (!_isTransaction(s)) return null;
    final paise = ((s.amount ?? 0) * 100).round();
    final sec = s.receivedAt.millisecondsSinceEpoch ~/ 1000;
    return '${s.type}|$paise|$sec';
  }

  static bool _isPreferredBank(String? b, String? p) {
    if (p == null || p.isEmpty) return false;
    final c = normalizeBankKey(b);
    final pr = normalizeBankKey(p);
    return c.isNotEmpty && pr.isNotEmpty && c == pr;
  }

  static bool _isKnownBank(String? b) {
    final k = normalizeBankKey(b);
    return k.isNotEmpty && k != 'UNKNOWN' && k != 'N/A';
  }

  static SmsModel _pickPreferred(SmsModel a, SmsModel b, {String? primaryBank}) {
    final aP = _isPreferredBank(a.bank, primaryBank);
    final bP = _isPreferredBank(b.bank, primaryBank);
    if (aP != bP) return aP ? a : b;
    final aK = _isKnownBank(a.bank);
    final bK = _isKnownBank(b.bank);
    if (aK != bK) return aK ? a : b;
    return a;
  }

  static Future<void> upsertWithDedup(Box<SmsModel> box, SmsModel cand, {String? primaryBank}) async {
    final fp = _fingerprint(cand);
    if (fp == null) {
      await box.add(cand);
      return;
    }
    final matches = box.values.where((s) => _fingerprint(s) == fp).toList();
    if (matches.isEmpty) {
      await box.add(cand);
      await _applySelfTransferDefaults(box, cand);
      return;
    }
    SmsModel preferred = cand;
    for (final e in matches) preferred = _pickPreferred(preferred, e, primaryBank: primaryBank);
    final toDelete = <dynamic>[];
    for (final e in matches) if (!identical(e, preferred) && e.key != null) toDelete.add(e.key);
    if (identical(preferred, cand)) {
      await box.add(cand);
      if (toDelete.isNotEmpty) await box.deleteAll(toDelete);
      await _applySelfTransferDefaults(box, cand);
      return;
    }
    if (toDelete.isNotEmpty) await box.deleteAll(toDelete);
    await _applySelfTransferDefaults(box, preferred);
  }

  static Future<void> _applySelfTransferDefaults(Box<SmsModel> box, SmsModel tx) async {
    if (!_isTransaction(tx)) return;
    final cp = TransactionLinkUtils.findSelfTransferCounterpart(tx, box.values);
    if (cp == null) return;
    if (tx.includeInAnalysis) { tx.includeInAnalysis = false; await tx.save(); }
    if (cp.includeInAnalysis) { cp.includeInAnalysis = false; await cp.save(); }
  }

  static Future<int> removeExistingDuplicates(Box<SmsModel> box, {String? primaryBank}) async {
    final keep = <String, SmsModel>{};
    final toDelete = <dynamic>[];
    for (final s in box.values) {
      final fp = _fingerprint(s);
      if (fp == null) continue;
      final cur = keep[fp];
      if (cur == null) { keep[fp] = s; continue; }
      final pref = _pickPreferred(cur, s, primaryBank: primaryBank);
      if (identical(pref, cur)) { if (s.key != null) toDelete.add(s.key); } else { if (cur.key != null) toDelete.add(cur.key); keep[fp] = s; }
    }
    if (toDelete.isNotEmpty) await box.deleteAll(toDelete);
    for (final tx in box.values) {
      if (!_isTransaction(tx)) continue;
      final cp = TransactionLinkUtils.findSelfTransferCounterpart(tx, box.values);
      if (cp == null) continue;
      if (tx.includeInAnalysis) { tx.includeInAnalysis = false; await tx.save(); }
      if (cp.includeInAnalysis) { cp.includeInAnalysis = false; await cp.save(); }
    }
    return toDelete.length;
  }
}
