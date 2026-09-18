class SmsParserTestCases {
  static final Map<String, List<Map<String, String>>> byBank = {
    'SBI': [
      {
        'sender': 'VA-SBIUPI-S',
        'body': 'Dear UPI user A/C X6210 debited by 40.00 on date 19Feb26 trf to ASHOK S SHETTY Refno 943520622964 If not u? call-1800111109 for other services-18001234-SBI',
      },
    ],
    'HDFC': [
      {
        'sender': 'AD-HDFC-B',
        'body': 'Rs 250.00 debited from a/c XXXXXXXX5678 to MARY SMITH UPI on 15-Dec-23',
      },
      {
        'sender': 'VD-HDFCBN-P',
        'body': 'Rs.2,750 Voucher & 5% cashback on Top Brands with your Lifetime FREE HDFC Bank PIXEL Credit Card. Apply https://1.hdfc.bank.in/HDFCBK/s/5R90vN1V T&C',
      },
    ],
    'ICICI': [
      {
        'sender': 'AX-ICICIT-S',
        'body': 'ICICI Bank Acc XX637 is debited with Rs. 100.40 on 30-Sep-24 VIN*ATOM TECH. Available bal: Rs. 10,898.52. For dispute call 18002662 or SMS BLOCK 637 to 9215676766.',
      },
      {
        'sender': 'JX-ICICIB-S',
        'body': 'ICICI Bank Acct XX637 debited for Rs 149.00 on 18-Mar-26; MC DONALDS credited. UPI:607701977736. Call 18002662 for dispute. SMS BLOCK 637 to 9215676766.',
      },
      {
        'sender': 'JX-ICICIB-S',
        'body': 'REMINDER: Airtel Axis Bank Credit Card with a credit limit up to Rs 5,00,000 is waiting for 9742991840 !Enjoy cashback up to Rs 18000. Apply today i.airtel.in/TopCreditCard42',
      },
      {
        'sender': 'JX-ICICIB-S',
        'body': 'IMPORTANT! Bill of Rs 2764.48 for your Airtel Black ID 10101010584686 was due on 06-OCT-2023. Please pay immediately to avoid service interruption. Click here https://www.airtel.in/5/apbbnkbillreminder  Ignore if already paid.',
      },
      {
        'sender': 'JX-ICICIB-S',
        'body': 'We have refunded Rs.718.00 and should reflect in 5-7 working days. You can check your refund status by going to Profile-Your Orders.- BookMyShow',
      },
      {
        'sender': 'AX-IDFCBK-S',
        'body': 'ICICI Bank Acct XX853 debited for Rs 108.00 on 10-Dec-25; Punjab Sind Dai credited. UPI:201218155913. Call 18002662 for dispute. SMS BLOCK 853 to 9215676766.',
      },
    ],
    'AXIS': [
      {
        'sender': 'JX-AXISBZ-S',
        'body': 'AXIS Bank Account XX853 credited:Rs. 12,500.00 on 14-Feb-26. Info BIL*INFT*FBI1760579*Family*. Available Balance is Rs. 13,781.43.',
      },
    ],
    'CANARA': [
      {
        'sender': 'AD-CANBNK-S',
        'body': 'Rs.105.00 paid thru A/C XX1740 on 17-2-26 12:29:23 to B Q CANTEEN, UPI Ref 118775989017. If not done, SMS BLOCKUPI to 9901771222.-Canara BankRs.',
      },
      {
        'sender': 'AD-CANBNK-S',
        'body': '150.00 paid thru A/C XX1740 on 17-2-26 20:44:33 to Spices N Chefs , UPI Ref 604853736555. If not done, SMS BLOCKUPI to 9901771222.-Canara Bank',
      },
      {
        'sender': 'AX-CANBNK-S',
        'body': 'Your a/c no. XX1740 has been credited with Rs.7500.00 on 2/17/26 9:36 PM from a/c no. XX6207 (UPI Ref no 102732366447)-Canara Bank',
      },
    ],
    'CENTRAL_BANK': [
      {
        'sender': 'AD-CENTBK-T',
        'body': 'A/c XX0842 credited by Rs. 230.00 on 25022026 via UPI from Sumit  Sagar              via Ref No. 359690112293. -CBoI',
      },
      {
        'sender': 'JX-CENTBK-S',
        'body': 'You have received a UPI mandate collect request from NOV DIGITAL ENTERTAINMENT PRIVATE LIMITED for INR 299.00. Log in to the Google Pay app to authorize - Axis Bank',
      },
      {
        'sender': 'JX-CENTBK-S',
        'body': 'Jio Postpaid Bill Payment has requested money from you on Google Pay. On approving the request, INR 2824.92 will be debited from your A/c - Axis Bank',
      },
      {
        'sender': 'JX-CENTBK-S',
        'body': 'Dear Man, Thanks for placing order OID1035530. We have received your order of amount INR 675.0 -AMUL.',
      },
      {
        'sender': 'JX-CENTBK-S',
        'body': "Congratulations 8709346228! You're pre-qualified for Airtel Axis Bank Credit card. Now enjoy 1. Rs 500 cashback on food and grocery delivery every month* 2. Credit limit - up to Rs 500000 3. Annual savings - up to Rs 16000 4. Up to 25% cashback on Airtel bills and recharges Apply now https://i.airtel.in/AxisCard28",
      },
      {
        'sender': 'JX-CENTBK-S',
        'body': 'Forecast! Your CREDIT SCORE has won Rs.1,06,789 at EMI of Rs.3385 for 36 months. No Bank Visit Needed. Apply now http://a1.Freo.in/FREOYN/D5335M5 *T&C - Freo',
      },
      {
        'sender': 'JX-CENTBK-S',
        'body': 'ATTENTION! Your CIBIL = Rs.1,18,000 at an EMI of Rs.5655 for 24 months. Hurry, this credit expires soon. Claim: http://a1.Freo.in/FREOYN/KYkjEOl T&C -Freo',
      },
      {
        'sender': 'JX-CENTBK-S',
        'body': 'Airtel Warning: SPAM | Rs20,400 earned using no-app method. Signals sent daily. Join before entry link expires. https://urllinkcto.com/wj1f',
      },
      {
        'sender': 'JX-CENTBK-S',
        'body': 'Your PUC certificate validity is 2026-07-03 and payment received for certificate  is Rs. 50 (excluding GST). (MoRTH)',
      },
      {
        'sender': 'JX-CENTBK-S',
        'body': 'A/c XX3469 credited by Rs. 290.00 on 19032026 via UPI from Shreshth  Basra           via Ref No. 607876034409. -CBoI',
      },
      {
        'sender': 'JX-CENTBK-S',
        'body': 'A/c 3XXXXX3469 debited by Rs. 867 Total Bal: Rs.  30,390.89 CR Clr Bal: Rs. 30,390.89 CR. -CBoI',
      },
    ],
    'FEDERAL': [
      {
        'sender': 'AD-FEDBNK-T',
        'body': 'Dear SBI User, your A/c X5983-credited by Rs.170 on 02Mar26 transfer from KRISHNA VATSAL  MISHRA Ref No 642730535794 -SBI',
      },
      {
        'sender': 'AX-FEDBNK-S',
        'body': 'Rs 46.00 sent via UPI on 02-03-2026 at 21:50:34 to NEW YOUTH CORNE.Ref:642776121851.Not you? Call 18004251199/SMS BLOCKUPI to 98950 88888 -Federal Bank',
      },
      {
        'sender': 'JX-FEDBNK-S',
        'body': 'Rs 10000.00 sent via UPI on 03-10-2025 at 01:34:42 to AKASH  SHAW.Ref:340913012765.Not you? Call 18004251199/SMS BLOCKUPI to 98950 88888 -Federal Bank',
      },
    ],
    'SLICE': [
      {
        'sender': 'JX-SLCEIT-S',
        'body': 'Your slice credit card transaction of Rs. 120 on Ms the indian kitchen is successful. If not you, call 08048329999 - slice',
      },
      {
        'sender': 'JX-SLCEIT-S',
        'body': 'PMSBY Enrollment Submitted Successfully to HDFC Bank.Policy Ref no. is SBY34847543.Policy will be issued after premium is debited within 7 days.',
      },
      {
        'sender': 'JX-SLCEIT-S',
        'body': 'Rs. 50 sent from a/c xx2993 on 19-Mar-26 to Aditanshu Jayanta Sahu (UPI Ref: 607883720192). Not you? Call 080-4832-9999 - slice',
      },
    ],
    'UNKNOWN': [
      {
        'sender': 'JX-ADHAAR',
        'body': 'Dear Resident,We have received your payment of Rs.50.00 for Appointment ID (1665988255855) on 17-Oct-22.Please keep this SMS as a receipt for your record.',
      },
      {
        'sender': 'JX-TPFIBR-S',
        'body': 'Dear Customer,Your payment of Rs.9912.00 for your Tata Play Fiber account has been received on 09-06-2025 18:34.For more details, visit: tpfiber-mapp.app.link/download-invoice or call 18001207777.',
      },
      {
        'sender': 'JX-BPCLIN-S',
        'body': "Thanks for fuelling at BPCL's LAXMI AUTOMOBILES using UFill.You received FREE FUEL of Rs 2.Amt Paid: Rs 200UFill Amt: Rs 202Fuelled: Rs 202E Receipt: vms.bpcl.in/r/iDwZMCAS7y",
      },
      {
        'sender': 'JX-BPCLIN-S',
        'body': 'Congrats, Y0UR Received Rs.450000 L0AN is Approve on 13-O9-2O24. Zero documentation. Withdraw direct T0 Y0UR A/c. SR3.in/O10CA-2i2B9C80i11i',
      },
      {
        'sender': 'CP-EASEBZ-S',
        'body': "Dear Customer, Thank you for making a successful transaction. Your transaction with TXN ID - E2512070QCEWRS has been successfully processed. Amount deducted is Rs. 1610.0 -Easebuzz",
      },
      {
        'sender': 'CP-SBIUPI-S',
        'body': "Dear UPI User, UPI AutoPay for Spotify India debit of Rs.59.00 is scheduled on .17/02/26, 36971d6eb1264635954705020a01e11c@ibl. Please ensure sufficient balance in your account. -SBI",
      },
      {
        'sender': 'VM-MYLENV-S',
        'body': "Dear 93216112XX,Rs.5000 Bonus to be credited on My11Circle.DEL vs RAJPrize Pool - 9,25,00,000 (9.25Cr)Entry Fees - Rs.49Click - http://gmg.im/fTTS4u",
      },
      {
        'sender': 'TX-PHONEPE-S',
        'body': "Burger King India has requested money from you on PhonePe. Rs.564.9 will be debited from your account on approving the request - https://phone.pe/PHONPE/x4n2trua",
      },
    ],
  };

  static List<Map<String, String>> get flattened {
    final List<Map<String, String>> all = [];
    byBank.forEach((bank, cases) {
      for (final item in cases) {
        all.add({
          'bankGroup': bank,
          'sender': item['sender'] ?? '',
          'body': item['body'] ?? '',
        });
      }
    });
    return all;
  }
}