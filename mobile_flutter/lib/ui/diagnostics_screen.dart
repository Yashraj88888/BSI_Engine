/// Training Diagnostics UI Screen (§10.1)
///
/// Proof-of-on-device-training widget that provides visual transparency:
///
///   • Federated Coordinator State (round ID, model version, DP params)
///   • On-Device SGD Training Metrics (loss before/after, sample count)
///   • Differential Privacy Sensitivity Bound (raw/clipped L₂ norms)
///   • Action buttons for training, summary upload, and round advance

import 'package:flutter/material.dart';

class DiagnosticsScreen extends StatelessWidget {
  final int roundId;
  final int modelVersion;
  final int localExamples;
  final double lossBefore;
  final double lossAfter;
  final double rawDeltaNorm;
  final double clippedDeltaNorm;
  final bool isUploading;
  final VoidCallback onRunTraining;
  final VoidCallback onUploadSummary;
  final VoidCallback onAdvanceRound;

  const DiagnosticsScreen({
    super.key,
    required this.roundId,
    required this.modelVersion,
    required this.localExamples,
    required this.lossBefore,
    required this.lossAfter,
    required this.rawDeltaNorm,
    required this.clippedDeltaNorm,
    required this.isUploading,
    required this.onRunTraining,
    required this.onUploadSummary,
    required this.onAdvanceRound,
  });

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(
        title: const Text('BSI Edge AI Diagnostics'),
        backgroundColor: cs.primary,
        foregroundColor: cs.onPrimary,
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          // ── Section 1: Coordinator State ────────────────────────
          _buildCard(
            context,
            title: 'Federated Coordinator State',
            icon: Icons.hub_outlined,
            rows: [
              _row('Active Round ID', '$roundId'),
              _row('Model Version', '$modelVersion'),
              _row('Target DP Delta (δ)', '1e-05'),
              _row('Local DP Noise (σ)', '1.2'),
              _row('L₂ Clip Norm (C)', '2.0'),
              _row('DP Mode', 'Distributed (Edge Noise)'),
            ],
          ),
          const SizedBox(height: 12),

          // ── Section 2: Training Metrics ─────────────────────────
          _buildCard(
            context,
            title: 'On-Device SGD Training Metrics',
            icon: Icons.model_training_outlined,
            rows: [
              _row('Local Training Samples', '$localExamples'),
              _row('Pre-Training Loss', lossBefore.toStringAsFixed(4)),
              _row('Post-Training Loss', lossAfter.toStringAsFixed(4)),
              _row(
                'Delta Loss (ΔL)',
                (lossAfter - lossBefore).toStringAsFixed(4),
                valueColor:
                    lossAfter < lossBefore ? Colors.green : Colors.red,
              ),
            ],
          ),
          const SizedBox(height: 12),

          // ── Section 3: DP Sensitivity Bound ─────────────────────
          _buildCard(
            context,
            title: 'Differential Privacy Sensitivity Bound',
            icon: Icons.shield_outlined,
            rows: [
              _row('L₂ Norm Before Clipping',
                  rawDeltaNorm.toStringAsFixed(4)),
              _row('L₂ Norm After Clipping (C=2.0)',
                  clippedDeltaNorm.toStringAsFixed(4)),
              _row(
                'Clipping Applied',
                rawDeltaNorm > 2.0 ? 'Yes (scaled down)' : 'No (within bound)',
                valueColor:
                    rawDeltaNorm > 2.0 ? Colors.orange : Colors.green,
              ),
            ],
          ),
          const SizedBox(height: 12),

          // ── Section 4: Model Dimensionality ─────────────────────
          _buildCard(
            context,
            title: 'Model Contract Verification',
            icon: Icons.verified_outlined,
            rows: [
              _row('Feature Dimension', '143'),
              _row('Number of Classes', '11'),
              _row('Total Parameters', '1,584'),
              _row('Flat Layout', 'W[143×11] ∥ b[11]'),
            ],
          ),
          const SizedBox(height: 24),

          // ── Action Buttons ──────────────────────────────────────
          ElevatedButton.icon(
            icon: isUploading
                ? const SizedBox(
                    width: 18,
                    height: 18,
                    child:
                        CircularProgressIndicator(strokeWidth: 2))
                : const Icon(Icons.bolt),
            label: Text(isUploading
                ? 'Training...'
                : '1. Train Locally & Upload Noised Delta'),
            style: ElevatedButton.styleFrom(
              padding: const EdgeInsets.symmetric(vertical: 14),
              backgroundColor: cs.primary,
              foregroundColor: cs.onPrimary,
            ),
            onPressed: isUploading ? null : onRunTraining,
          ),
          const SizedBox(height: 10),
          OutlinedButton.icon(
            icon: const Icon(Icons.cloud_upload_outlined),
            label: const Text('2. Upload Privacy-Safe Spend Summary'),
            style: OutlinedButton.styleFrom(
                padding: const EdgeInsets.symmetric(vertical: 14)),
            onPressed: isUploading ? null : onUploadSummary,
          ),
          const SizedBox(height: 10),
          TextButton.icon(
            icon: const Icon(Icons.fast_forward),
            label: const Text('3. Advance Central Round on PC'),
            onPressed: isUploading ? null : onAdvanceRound,
          ),
        ],
      ),
    );
  }

  Widget _buildCard(
    BuildContext context, {
    required String title,
    required IconData icon,
    required List<Widget> rows,
  }) {
    return Card(
      elevation: 2,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(icon, size: 20, color: Theme.of(context).colorScheme.primary),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    title,
                    style: const TextStyle(
                        fontWeight: FontWeight.bold, fontSize: 15),
                  ),
                ),
              ],
            ),
            const Divider(height: 20),
            ...rows,
          ],
        ),
      ),
    );
  }

  Widget _row(String label, String value, {Color? valueColor}) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Flexible(
            child: Text(
              label,
              style: const TextStyle(color: Colors.black54, fontSize: 13),
            ),
          ),
          Text(
            value,
            style: TextStyle(
              fontWeight: FontWeight.w600,
              fontSize: 13,
              color: valueColor,
            ),
          ),
        ],
      ),
    );
  }
}
