from pathlib import Path
import re
p = Path("work/GroundLevelStatuss/app/src/main/java/com/groundlevel/statuss/MainActivity.kt")
if not p.exists():
    matches = list(Path("work").rglob("MainActivity.kt"))
    if not matches: raise SystemExit("MainActivity.kt missing from source archive")
    p = matches[0]
s = p.read_text()

def once(old, new, label):
    global s
    if old not in s: raise SystemExit("Missing patch anchor: " + label)
    s = s.replace(old, new, 1)

once('val active:Boolean=true, val authUid:String="")',
     'val active:Boolean=true, val authUid:String="", val deviceId:String="")',
     "add local device binding")

once('val context = LocalContext.current',
     'val context = LocalContext.current\n    val currentDeviceId = remember { Settings.Secure.getString(context.contentResolver, Settings.Secure.ANDROID_ID).orEmpty() }',
     "read stable Android device ID")

# Bind only legacy local-only accounts already present on this device. New installs have no such local cache.
anchor = 'var accounts by remember { mutableStateOf(runCatching { gson.fromJson<List<LocalAccount>>(prefs.getString("local_accounts", "[]"), accountType) ?: emptyList() }.getOrDefault(emptyList())) }'
once(anchor, anchor + '''
    LaunchedEffect(currentDeviceId) {
        if (currentDeviceId.isNotBlank()) {
            val deviceBound = accounts.map { account ->
                if (account.authUid.orEmpty().isBlank() && account.passHash.isNotBlank() && account.deviceId.orEmpty().isBlank())
                    account.copy(deviceId=currentDeviceId) else account
            }
            if (deviceBound != accounts) {
                accounts = deviceBound
                prefs.edit().putString("local_accounts", gson.toJson(deviceBound)).apply()
            }
        }
    }''', "bind pre-existing local accounts to this device")

s = s.replace('cached?.passHash.orEmpty(),d.getBoolean("active")?:true,d.getString("authUid")?:"")',
              'cached?.passHash.orEmpty(),d.getBoolean("active")?:true,d.getString("authUid")?:"",cached?.deviceId.orEmpty())')

# Successful Firebase login marks this device as the local session device.
s = s.replace('accountRole,doc.getString("hubId")?:"","",doc.getBoolean("active")?:true,uid)',
              'accountRole,doc.getString("hubId")?:"","",doc.getBoolean("active")?:true,uid,currentDeviceId)')

old = 'catch(e:Exception) { auth.signOut(); notice="Login failed. Check your administrator-issued User ID and passcode, then verify your internet connection. Local accounts cannot be migrated automatically." }'
new = '''catch(e:Exception) {
                auth.signOut()
                val local = accounts.firstOrNull {
                    it.userId.equals(userId.trim(), true) && it.active &&
                    it.authUid.orEmpty().isBlank() && it.deviceId.orEmpty()==currentDeviceId &&
                    it.passHash==digest(passcode)
                }
                if (local != null && currentDeviceId.isNotBlank()) {
                    try {
                        val created = auth.createUserWithEmailAndPassword(authEmail(userId), passcode).await()
                        val migrated = local.copy(authUid=created.user?.uid.orEmpty(), deviceId=currentDeviceId)
                        writeProfile(migrated)
                        signedIn = migrated
                        saveAccounts(accounts.map { if(it.userId==local.userId) migrated else it })
                        loadCloudData(migrated)
                        notice = "Existing account on this device connected to Firebase."
                        passcode = ""
                    } catch(m:Exception) {
                        auth.signOut()
                        notice = "Login failed. Check your administrator-issued credentials and internet connection."
                    }
                } else {
                    notice = "Login failed. Check your administrator-issued User ID and passcode, then verify your internet connection."
                }
            }'''
once(old, new, "preserve only device-bound legacy account migration")

if 'Local account migrated to Firebase' in s:
    raise SystemExit("Unrestricted account migration remains")
if 'deviceId:String=""' not in s or 'currentDeviceId' not in s:
    raise SystemExit("Device binding patch incomplete")
p.write_text(s)
print("Device-bound legacy sign-in compatibility added:", p)
