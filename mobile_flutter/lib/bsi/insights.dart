import 'package:flutter/material.dart';

class BsiColors {
  static const Map<String, Color> categoryColors = {
    'Food': Color(0xFFE57373),
    'Groceries': Color(0xFF81C784),
    'Transport': Color(0xFF64B5F6),
    'Shopping': Color(0xFFBA68C8),
    'Utilities': Color(0xFFFFB74D),
    'Entertainment': Color(0xFF4DB6AC),
    'Health': Color(0xFFF06292),
    'Rent': Color(0xFF7986CB),
    'Transfer': Color(0xFF90A4AE),
    'Income': Color(0xFFA5D6A7),
    'Misc': Color(0xFFBDBDBD),
  };
  static Color forCategory(String c) => categoryColors[c] ?? Colors.grey;
}
