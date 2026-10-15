// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'sms_model.dart';

// **************************************************************************
// TypeAdapterGenerator
// **************************************************************************

class SmsModelAdapter extends TypeAdapter<SmsModel> {
  @override
  final int typeId = 0;

  @override
  SmsModel read(BinaryReader reader) {
    final numOfFields = reader.readByte();
    final fields = <int, dynamic>{
      for (int i = 0; i < numOfFields; i++) reader.readByte(): reader.read(),
    };
    return SmsModel(
      sender: fields[0] as String,
      body: fields[1] as String,
      receivedAt: fields[2] as DateTime,
      amount: fields[3] as double?,
      type: fields[4] as String?,
      tag: fields[5] as String?,
      bank: fields[6] as String?,
      availableBalance: fields[8] as double?,
      splitIds: (fields[7] as List?)?.cast<String>(),
      legacyAmount: fields[9] as double?,
      splitStatus: fields[10] as String?,
      includeInAnalysis: (fields[11] as bool?) ?? true,
      transactionId: fields[12] as String?,
      merchantId: fields[13] as String?,
      paymentMode: fields[14] as String?,
    );
  }

  @override
  void write(BinaryWriter writer, SmsModel obj) {
    writer
      ..writeByte(15)
      ..writeByte(0)
      ..write(obj.sender)
      ..writeByte(1)
      ..write(obj.body)
      ..writeByte(2)
      ..write(obj.receivedAt)
      ..writeByte(3)
      ..write(obj.amount)
      ..writeByte(4)
      ..write(obj.type)
      ..writeByte(5)
      ..write(obj.tag)
      ..writeByte(6)
      ..write(obj.bank)
      ..writeByte(8)
      ..write(obj.availableBalance)
      ..writeByte(7)
      ..write(obj.splitIds)
      ..writeByte(9)
        ..write(obj.legacyAmount)
        ..writeByte(10)
        ..write(obj.splitStatus)
      ..writeByte(11)
        ..write(obj.includeInAnalysis)
        ..writeByte(12)
        ..write(obj.transactionId)
        ..writeByte(13)
        ..write(obj.merchantId)
        ..writeByte(14)
        ..write(obj.paymentMode);
  }

  @override
  int get hashCode => typeId.hashCode;

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is SmsModelAdapter &&
          runtimeType == other.runtimeType &&
          typeId == other.typeId;
}
