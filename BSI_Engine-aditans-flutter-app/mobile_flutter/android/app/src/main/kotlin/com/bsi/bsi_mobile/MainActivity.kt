package com.bsi.bsi_mobile

import android.provider.Telephony
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.embedding.android.FlutterActivity
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
	private val channelName = "com.bsi.bsi_mobile/sms"

	override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
		super.configureFlutterEngine(flutterEngine)
		MethodChannel(flutterEngine.dartExecutor.binaryMessenger, channelName).setMethodCallHandler { call, result ->
			if (call.method != "readInbox") {
				result.notImplemented()
				return@setMethodCallHandler
			}
			val messages = mutableListOf<Map<String, Any?>>()
			contentResolver.query(Telephony.Sms.Inbox.CONTENT_URI, arrayOf(Telephony.Sms.ADDRESS, Telephony.Sms.BODY, Telephony.Sms.DATE), null, null, "date DESC")?.use { cursor ->
				val address = cursor.getColumnIndexOrThrow(Telephony.Sms.ADDRESS)
				val body = cursor.getColumnIndexOrThrow(Telephony.Sms.BODY)
				val date = cursor.getColumnIndexOrThrow(Telephony.Sms.DATE)
				while (cursor.moveToNext()) messages.add(mapOf("address" to cursor.getString(address), "body" to cursor.getString(body), "date" to cursor.getLong(date)))
			}
			result.success(messages)
		}
	}
}
