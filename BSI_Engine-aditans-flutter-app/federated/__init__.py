"""Federated Learning Layer.

Emulates the Flower (flwr) client/server round described in Pipeline.pdf using
pure numpy so it runs anywhere. The shared model is a multinomial softmax
classifier whose weights/biases are what actually cross the network — never raw
data (Stage 5: "Encrypt and transmit only the weight delta").
"""
