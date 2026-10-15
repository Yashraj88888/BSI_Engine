/// Local Spend Overview & Balance Screen (§2.2)
///
/// Displays local financial health completely calculated on-device:
///   • Total spend & savings rate
///   • Income vs Expense breakdown
///   • Category-wise expenditure
///   • Quick links to SMS ingestion, local training, and Edge AI diagnostics

import 'package:flutter/material.dart';

class HomeScreen extends StatelessWidget {
  final double totalSpend;
  final double totalIncome;
  final Map<String, double> categoryTotals;
  final int transactionCount;
  final int anomalyCount;
  final double forecastNext30d;
  final VoidCallback onNavigateToTransactions;
  final VoidCallback onNavigateToDiagnostics;
  final VoidCallback onRefresh;

  const HomeScreen({
    super.key,
    required this.totalSpend,
    required this.totalIncome,
    required this.categoryTotals,
    required this.transactionCount,
    this.anomalyCount = 0,
    this.forecastNext30d = 0.0,
    required this.onNavigateToTransactions,
    required this.onNavigateToDiagnostics,
    required this.onRefresh,
  });

  @override
  Widget build(BuildContext context) {
    final netSavings = totalIncome - totalSpend;
    final savingsRate =
        totalIncome > 0 ? ((netSavings / totalIncome) * 100).clamp(0.0, 100.0) : 0.0;

    return Scaffold(
      backgroundColor: const Color(0xfff7f7fb),
      appBar: AppBar(
        title: const Text(
          'BSI Wallet',
          style: TextStyle(fontWeight: FontWeight.w800, letterSpacing: 0.5),
        ),
        actions: [
          IconButton(
            icon: const Icon(Icons.analytics_outlined),
            tooltip: 'Edge AI Diagnostics',
            onPressed: onNavigateToDiagnostics,
          ),
          IconButton(
            icon: const Icon(Icons.refresh),
            tooltip: 'Refresh',
            onPressed: onRefresh,
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async => onRefresh(),
        child: ListView(
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
          children: [
            // ── Hero Card: Net Savings & Spend ─────────────────────
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(24),
              decoration: BoxDecoration(
                gradient: const LinearGradient(
                  colors: [Color(0xff2d2b55), Color(0xff1e1e38)],
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                ),
                borderRadius: BorderRadius.circular(28),
                boxShadow: [
                  BoxShadow(
                    color: const Color(0xff2d2b55).withValues(alpha: 0.35),
                    blurRadius: 18,
                    offset: const Offset(0, 8),
                  ),
                ],
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text(
                        'LOCAL TOTAL SPEND',
                        style: TextStyle(
                          color: Color(0xffa5a4cf),
                          fontSize: 12,
                          fontWeight: FontWeight.w800,
                          letterSpacing: 1.5,
                        ),
                      ),
                      Container(
                        padding:
                            const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                        decoration: BoxDecoration(
                          color: const Color(0xff433f85),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Text(
                          '$transactionCount txns',
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 11,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(
                    '₹${totalSpend.toStringAsFixed(0)}',
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 38,
                      fontWeight: FontWeight.w900,
                    ),
                  ),
                  const SizedBox(height: 14),
                  const Divider(color: Color(0xff433f85), height: 1),
                  const SizedBox(height: 14),
                  Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text(
                              'Income',
                              style: TextStyle(
                                color: Color(0xffa5a4cf),
                                fontSize: 11,
                              ),
                            ),
                            Text(
                              '₹${totalIncome.toStringAsFixed(0)}',
                              style: const TextStyle(
                                color: Color(0xff86efac),
                                fontWeight: FontWeight.w700,
                                fontSize: 16,
                              ),
                            ),
                          ],
                        ),
                      ),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text(
                              'Savings Rate',
                              style: TextStyle(
                                color: Color(0xffa5a4cf),
                                fontSize: 11,
                              ),
                            ),
                            Text(
                              '${savingsRate.toStringAsFixed(1)}%',
                              style: const TextStyle(
                                color: Colors.white,
                                fontWeight: FontWeight.w700,
                                fontSize: 16,
                              ),
                            ),
                          ],
                        ),
                      ),
                      if (forecastNext30d > 0)
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Text(
                                '30d Forecast',
                                style: TextStyle(
                                  color: Color(0xffa5a4cf),
                                  fontSize: 11,
                                ),
                              ),
                              Text(
                                '₹${forecastNext30d.toStringAsFixed(0)}',
                                style: const TextStyle(
                                  color: Color(0xfffdba74),
                                  fontWeight: FontWeight.w700,
                                  fontSize: 16,
                                ),
                              ),
                            ],
                          ),
                        ),
                    ],
                  ),
                ],
              ),
            ),
            const SizedBox(height: 20),

            // ── Quick Action Tiles ────────────────────────────────
            Row(
              children: [
                Expanded(
                  child: _quickActionButton(
                    icon: Icons.receipt_long_outlined,
                    label: 'Transactions',
                    onTap: onNavigateToTransactions,
                    color: const Color(0xff5b5ce2),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: _quickActionButton(
                    icon: Icons.hub_outlined,
                    label: 'Edge AI Sync',
                    onTap: onNavigateToDiagnostics,
                    color: const Color(0xff059669),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 24),

            // ── Spending by Category ──────────────────────────────
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text(
                  'Spending by Category',
                  style: TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w800,
                    color: Color(0xff1e1d2b),
                  ),
                ),
                Text(
                  '${categoryTotals.length} categories',
                  style: const TextStyle(
                    fontSize: 12,
                    color: Color(0xff657178),
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),

            if (categoryTotals.isEmpty)
              Container(
                padding: const EdgeInsets.all(24),
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(20),
                ),
                child: const Center(
                  child: Text(
                    'No transactions recorded yet.\nScan SMS or enter an expense.',
                    textAlign: TextAlign.center,
                    style: TextStyle(color: Color(0xff657178), height: 1.4),
                  ),
                ),
              )
            else
              ...categoryTotals.entries.map((entry) {
                final ratio = totalSpend > 0 ? (entry.value / totalSpend) : 0.0;
                return Container(
                  margin: const EdgeInsets.only(bottom: 8),
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(16),
                  ),
                  child: Row(
                    children: [
                      Container(
                        width: 40,
                        height: 40,
                        decoration: BoxDecoration(
                          color: const Color(0xffe7e7ff),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Icon(
                          _getCategoryIcon(entry.key),
                          color: const Color(0xff5b5ce2),
                          size: 20,
                        ),
                      ),
                      const SizedBox(width: 14),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              entry.key,
                              style: const TextStyle(
                                fontWeight: FontWeight.w700,
                                fontSize: 14,
                              ),
                            ),
                            const SizedBox(height: 4),
                            LinearProgressIndicator(
                              value: ratio.clamp(0.0, 1.0),
                              backgroundColor: const Color(0xfff0f0f5),
                              valueColor: const AlwaysStoppedAnimation<Color>(
                                Color(0xff5b5ce2),
                              ),
                              minHeight: 4,
                              borderRadius: BorderRadius.circular(2),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(width: 16),
                      Text(
                        '₹${entry.value.toStringAsFixed(0)}',
                        style: const TextStyle(
                          fontWeight: FontWeight.w800,
                          fontSize: 15,
                        ),
                      ),
                    ],
                  ),
                );
              }),
          ],
        ),
      ),
    );
  }

  Widget _quickActionButton({
    required IconData icon,
    required String label,
    required VoidCallback onTap,
    required Color color,
  }) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(18),
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 16),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(18),
          border: Border.all(color: const Color(0xffe5e5ea)),
        ),
        child: Row(
          children: [
            Container(
              padding: const EdgeInsets.all(8),
              decoration: BoxDecoration(
                color: color.withValues(alpha: 0.12),
                borderRadius: BorderRadius.circular(10),
              ),
              child: Icon(icon, color: color, size: 20),
            ),
            const SizedBox(width: 10),
            Text(
              label,
              style: const TextStyle(
                fontWeight: FontWeight.w700,
                fontSize: 13,
                color: Color(0xff1e1d2b),
              ),
            ),
          ],
        ),
      ),
    );
  }

  IconData _getCategoryIcon(String category) {
    switch (category.toLowerCase()) {
      case 'food':
        return Icons.restaurant;
      case 'groceries':
        return Icons.shopping_basket;
      case 'transport':
        return Icons.directions_car;
      case 'shopping':
        return Icons.shopping_bag;
      case 'utilities':
        return Icons.receipt;
      case 'entertainment':
        return Icons.movie;
      case 'health':
        return Icons.medical_services;
      case 'rent':
        return Icons.home;
      case 'transfer':
        return Icons.swap_horiz;
      case 'income':
        return Icons.account_balance;
      default:
        return Icons.category;
    }
  }
}
