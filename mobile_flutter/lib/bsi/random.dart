import 'dart:math';
extension RandomGaussian on Random {
  double nextGaussian() {
    final u1 = nextDouble().clamp(1e-12, 1.0);
    final u2 = nextDouble();
    return sqrt(-2 * log(u1)) * cos(2 * pi * u2);
  }
}
