import '../models/sms_model.dart';

class TransactionLinkUtils {
  static bool _isTxn(SmsModel tx) => tx.type == 'credit' || tx.type == 'debit';

  static bool _isTransferMode(String? mode) {
    final m = (mode ?? '').toUpperCase();
    return m == 'UPI' || m == 'BANK_TRANSFER' || m == 'IMPS' || m == 'NEFT' || m == 'RTGS';
  }

  static bool _hasKnownBank(String? bank) {
    final b = (bank ?? '').trim().toUpperCase();
    return b.isNotEmpty && b != 'UNKNOWN' && b != 'N/A';
  }

  static bool _isRefundMessage(String body) {
    final lower = body.toLowerCase();
    return lower.contains('refund') ||
        lower.contains('reversal') ||
        lower.contains('credited back') ||
        lower.contains('chargeback') ||
        lower.contains('reversed');
  }

  static bool _sameAmount(double? a, double? b) {
    if (a == null || b == null) return false;
    return (a - b).abs() <= 0.01;
  }

  static SmsModel? findSelfTransferCounterpart(SmsModel tx, Iterable<SmsModel> all) {
    if (!_isTxn(tx)) return null;
    if (!_isTransferMode(tx.paymentMode)) return null;
    if (!_hasKnownBank(tx.bank)) return null;

    final txType = tx.type;
    for (final other in all) {
      if (identical(other, tx)) continue;
      if (!_isTxn(other)) continue;
      if (other.type == txType) continue;
      if (!_sameAmount(tx.amount, other.amount)) continue;
      if (!_isTransferMode(other.paymentMode)) continue;
      if (!_hasKnownBank(other.bank)) continue;
      if ((other.bank ?? '').trim().toUpperCase() == (tx.bank ?? '').trim().toUpperCase()) {
        continue;
      }

      final secondsDiff = tx.receivedAt.difference(other.receivedAt).inSeconds.abs();
      if (secondsDiff > 600) continue;

      final txId = (tx.transactionId ?? '').trim();
      final otherTxId = (other.transactionId ?? '').trim();
      final mId = (tx.merchantId ?? '').trim();
      final otherMId = (other.merchantId ?? '').trim();

      final strongMatch =
          (txId.isNotEmpty && otherTxId.isNotEmpty && txId == otherTxId) ||
          (mId.isNotEmpty && otherMId.isNotEmpty && mId == otherMId);

      final fallbackMatch = secondsDiff <= 120;

      if (strongMatch || fallbackMatch) {
        return other;
      }
    }

    return null;
  }

  static SmsModel? findRefundSourceDebit(SmsModel tx, Iterable<SmsModel> all) {
    if (tx.type != 'credit') return null;
    if (!_sameAmount(tx.amount, tx.amount)) return null;

    final txBodyRefund = _isRefundMessage(tx.body);
    final txMid = (tx.merchantId ?? '').trim();
    final txTid = (tx.transactionId ?? '').trim();

    for (final other in all) {
      if (identical(other, tx)) continue;
      if (other.type != 'debit') continue;
      if (!_sameAmount(tx.amount, other.amount)) continue;
      if (other.receivedAt.isAfter(tx.receivedAt)) continue;

      final age = tx.receivedAt.difference(other.receivedAt).inDays;
      if (age > 60) continue;

      final otherMid = (other.merchantId ?? '').trim();
      final otherTid = (other.transactionId ?? '').trim();
      final idMatch =
          (txMid.isNotEmpty && otherMid.isNotEmpty && txMid == otherMid) ||
          (txTid.isNotEmpty && otherTid.isNotEmpty && txTid == otherTid);

      final senderMatch = tx.sender.toLowerCase() == other.sender.toLowerCase();

      if (idMatch || (txBodyRefund && senderMatch)) {
        return other;
      }
    }

    return null;
  }
}
