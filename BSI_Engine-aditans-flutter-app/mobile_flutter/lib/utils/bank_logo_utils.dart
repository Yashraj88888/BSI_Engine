import 'package:flutter/material.dart';

/// Maps bank identifiers (from SMS parser) to their logo asset paths.
/// Returns null if no logo is available for the given bank.
String? getBankLogoAsset(String? bankName) {
  if (bankName == null || bankName.isEmpty || bankName == 'UNKNOWN') {
    return null;
  }

  final key = normalizeBankKey(bankName);
  final canonical = _bankAliases[key] ?? key;
  return _bankLogoMap[canonical] ?? _bankLogoMap[key];
}

/// Normalizes parser / sender bank labels to uppercase underscore keys.
String normalizeBankKey(String? bankName) {
  if (bankName == null) return '';
  return bankName.trim().toUpperCase().replaceAll(RegExp(r'\s+'), '_');
}

/// Map of bank identifier → asset path
const Map<String, String> _bankLogoMap = {
  // Public Sector Banks
  'SBI': 'assets/sbi.png',
  'STATE_BANK': 'assets/sbi.png',
  'BOB': 'assets/BoB.png',
  'BANK_OF_BARODA': 'assets/BoB.png',
  'CANARA': 'assets/canara.png',
  'PNB': 'assets/pnb.png',
  'PUNJAB_NATIONAL': 'assets/pnb.png',
  'UNION': 'assets/unionbank.png',
  'UNION_BANK': 'assets/unionbank.png',
  'INDIAN': 'assets/indianbank.png',
  'INDIAN_BANK': 'assets/indianbank.png',
  'CENTRAL': 'assets/centralbank.png',
  'CENTRAL_BANK': 'assets/centralbank.png',
  'BANK_OF_INDIA': 'assets/bankofindia.png',
  'BOI': 'assets/bankofindia.png',
  'INDIAN_OVERSEAS': 'assets/indianoverseas.png',

  // Major Private Banks
  'HDFC': 'assets/hdfc.png',
  'ICICI': 'assets/icici.png',
  'AXIS': 'assets/axis.png',
  'KOTAK': 'assets/kotak.png',
  'INDUSIND': 'assets/indusind.png',
  'SLICE': 'assets/slice.png',
  'YES': 'assets/yesbank.png',
  'YES_BANK': 'assets/yesbank.png',
};

/// Aliases from parser outputs or sender IDs to canonical bank keys.
const Map<String, String> _bankAliases = {
  'STATE_BANK_OF_INDIA': 'SBI',
  'SBIN': 'SBI',
  'PUNJAB_NATIONAL_BANK': 'PNB',
  'CENTRAL_BANK_OF_INDIA': 'CENTRAL',
  'CBOI': 'CENTRAL',
  'CENTBK': 'CENTRAL',
  'BANKOFINDIA': 'BANK_OF_INDIA',
  'SLIC': 'SLICE',
  'SLICEIT': 'SLICE',
};

/// A widget that displays the bank logo if available, or a fallback icon.
/// Use this in account cards and transaction tiles.
class BankLogoWidget extends StatelessWidget {
  final String? bankName;
  final double size;
  final Color? fallbackIconColor;
  final IconData fallbackIcon;
  final Color? fallbackBackgroundColor;
  final BoxShape shape;

  const BankLogoWidget({
    super.key,
    required this.bankName,
    this.size = 36,
    this.fallbackIconColor,
    this.fallbackIcon = Icons.account_balance_rounded,
    this.fallbackBackgroundColor,
    this.shape = BoxShape.circle,
  });

  @override
  Widget build(BuildContext context) {
    final logoPath = getBankLogoAsset(bankName);

    if (logoPath != null) {
      return Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
          shape: shape,
          color: Colors.white,
          border: Border.all(color: Colors.grey.withOpacity(0.15), width: 1),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withOpacity(0.06),
              blurRadius: 4,
              offset: const Offset(0, 2),
            ),
          ],
        ),
        child: ClipRRect(
          borderRadius: shape == BoxShape.circle
              ? BorderRadius.circular(size / 2)
              : BorderRadius.circular(4),
          child: Padding(
            padding: EdgeInsets.all(size * 0.12),
            child: Image.asset(
              logoPath,
              fit: BoxFit.contain,
              errorBuilder: (context, error, stackTrace) {
                return Icon(
                  fallbackIcon,
                  size: size * 0.5,
                  color: fallbackIconColor ?? Colors.grey,
                );
              },
            ),
          ),
        ),
      );
    }

    // Fallback: colored circle with icon
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        shape: shape,
        color: fallbackBackgroundColor ??
            const Color.fromRGBO(168, 168, 168, 0.2),
      ),
      child: Icon(
        fallbackIcon,
        size: size * 0.5,
        color: fallbackIconColor ?? Colors.grey,
      ),
    );
  }
}
