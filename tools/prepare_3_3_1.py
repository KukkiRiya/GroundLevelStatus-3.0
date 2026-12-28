from pathlib import Path
import re

root = Path("work")
projects = list(root.rglob("settings.gradle.kts")) + list(root.rglob("settings.gradle"))
if not projects:
    raise SystemExit("Gradle settings file not found in extracted source")
project = projects[0].parent
main = project / "app/src/main/java/com/groundlevel/statuss/MainActivity.kt"
gradle = project / "app/build.gradle.kts"
rules = project / "firestore.rules"
s = main.read_text()

def replace_once(old, new, label):
    global s
    if old not in s:
        raise SystemExit("Expected source section not found: " + label)
    s = s.replace(old, new, 1)

replace_once(
    "private enum class AccessRole { REGIONAL, HUB, EMPLOYEE }",
    """private enum class AccessRole { REGIONAL, HOM, SPOC, VCO, SYSTEM_OPERATOR }
private fun normalizedRole(role:String):String = when(role.trim().uppercase()) {
    "HUB", "HOM" -> "HOM"
    "SPOC" -> "SPOC"
    "VCO" -> "VCO"
    "EMPLOYEE", "SYSTEM_OPERATOR", "SYSTEM OPERATOR" -> "SYSTEM_OPERATOR"
    "REGIONAL", "ADMIN", "ADMINISTRATOR" -> "REGIONAL"
    else -> role.trim().uppercase()
}
private fun isRegionalRole(role:String) = normalizedRole(role)=="REGIONAL"
private fun isHubManagerRole(role:String) = normalizedRole(role) in setOf("HOM", "SPOC")
private fun isFieldRole(role:String) = normalizedRole(role) in setOf("VCO", "SYSTEM_OPERATOR")
private fun canManageAccounts(role:String) = isRegionalRole(role) || isHubManagerRole(role)
private fun canManageExams(role:String) = canManageAccounts(role)""",
    "role helpers"
)

for who in ("a", "current", "me", "it"):
    s = s.replace(f'{who}.role=="REGIONAL"', f'isRegionalRole({who}.role)')
    s = s.replace(f'{who}.role=="EMPLOYEE"', f'isFieldRole({who}.role)')
    s = s.replace(f'{who}.role=="HUB"', f'isHubManagerRole({who}.role)')
    s = s.replace(f'{who}.role!="EMPLOYEE"', f'canManageAccounts({who}.role)')
s = s.replace('d.getString("role")?:"EMPLOYEE"', 'normalizedRole(d.getString("role")?:"SYSTEM_OPERATOR")')
s = s.replace('mutableStateOf("HUB")', 'mutableStateOf("HOM")')
s = s.replace('} else if (accounts.none { isRegionalRole(it.role) } && !showCloudLogin) {', '} else if (false) {')

pattern = r'\} catch\(e:Exception\) \{ val local=accounts\.firstOrNull.*?notice="Login failed\. Check User ID, passcode and internet connection\." \}'
s, n = re.subn(pattern, '} catch(e:Exception) { auth.signOut(); notice="Login failed. Check your administrator-issued User ID and passcode, then verify your internet connection. Local accounts cannot be migrated automatically." }', s, count=1)
if n != 1:
    raise SystemExit("Could not safely remove automatic local account migration")

old_chips = '''if(isRegionalRole(me.role)) item { Row(horizontalArrangement=Arrangement.spacedBy(8.dp)){ FilterChip(selected=newRole=="HUB",onClick={newRole="HUB"},label={Text("Hub")}); FilterChip(selected=newRole=="EMPLOYEE",onClick={newRole="EMPLOYEE"},label={Text("Employee")}) } }
              if(isHubManagerRole(me.role)) item { Text("New account role: Employee") }'''
new_chips = '''if(isRegionalRole(me.role)) item { Row(horizontalArrangement=Arrangement.spacedBy(8.dp)){ FilterChip(selected=newRole=="HOM",onClick={newRole="HOM"},label={Text("HOM")}); FilterChip(selected=newRole=="SPOC",onClick={newRole="SPOC"},label={Text("SPOC")}) } }
              if(isHubManagerRole(me.role)) item { Row(horizontalArrangement=Arrangement.spacedBy(8.dp)){ FilterChip(selected=newRole=="VCO",onClick={newRole="VCO"},label={Text("VCO")}); FilterChip(selected=newRole=="SYSTEM_OPERATOR",onClick={newRole="SYSTEM_OPERATOR"},label={Text("System Operator")}) } }'''
replace_once(old_chips, new_chips, "role selection controls")

s = s.replace('val role=normalizedRole(if(isHubManagerRole(me.role)) newRole else newRole)', 'val role=normalizedRole(if(isRegionalRole(me.role) && newRole !in setOf("HOM","SPOC")) "HOM" else if(isHubManagerRole(me.role) && newRole !in setOf("VCO","SYSTEM_OPERATOR")) "VCO" else newRole)')
s = s.replace('(if(role=="HUB") "HUB" else "EMP")', '(if(role=="HOM") "HOM" else role.take(3))')
s = s.replace('"Hub ID (required for hub/employee)"', '"Hub ID (required for all assigned users)"')
s = s.replace('Text("GroundLevelStatus 3.3.0",fontWeight=FontWeight.Bold)', 'Text("GroundLevelStatus 3.3.1",fontWeight=FontWeight.Bold)')
s = s.replace('"role" to a.role', '"role" to normalizedRole(a.role)')
s = s.replace('if(!profile.exists() || profile.getBoolean("active")==false)', 'if(!profile.exists() || profile.getBoolean("active")!=true)')

old_login = '''val a=LocalAccount(doc.getString("userId")?:userId,doc.getString("name")?:userId,doc.getString("role")?:"EMPLOYEE",doc.getString("hubId")?:"","",doc.getBoolean("active")?:true,uid); if(!a.active){auth.signOut();notice="Account is inactive."}else { signedIn=a;'''
new_login = '''val profileUserId=profile.getString("userId")?:""; val profileRole=normalizedRole(profile.getString("role")?:""); val accountRole=normalizedRole(doc.getString("role")?:""); if(!profileUserId.equals(userId.trim(),true) || profileRole.isBlank() || profileRole!=accountRole) { auth.signOut(); notice="Account profile mismatch. Contact your administrator."; return@launch }; val a=LocalAccount(doc.getString("userId")?:userId,doc.getString("name")?:userId,accountRole,doc.getString("hubId")?:"","",doc.getBoolean("active")?:true,uid); if(!a.active){auth.signOut();notice="Account is inactive."}else { signedIn=a;'''
replace_once(old_login, new_login, "validate Firebase profile against account record")

s = s.replace('if(showExamDetails) {\n                item { Field("Exam name"', 'if(showExamDetails && canManageExams(me.role)) {\n                item { Field("Exam name"', 1)
s = s.replace('if(showExamDetails) {\n            item { Text("Assign Assessment"', 'if(showExamDetails) {\n            if(canManageExams(me.role)) {\n            item { Text("Assign Assessment"', 1)
s = s.replace('''            }
            item { Text("Exam assignments",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold) }''', '''            }
            }
            item { Text("Exam assignments",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold) }''', 1)
s = s.replace('(isFieldRole(it.role) && it.hubId==me.hubId)', '(it.hubId==me.hubId && (isFieldRole(it.role) || (normalizedRole(me.role)=="HOM" && normalizedRole(it.role)=="SPOC")))')
s = s.replace('val query=if(u==null) null else if(u.role=="REGIONAL") db.collection("ops_records") else if(u.role=="EMPLOYEE") db.collection("ops_records").whereEqualTo("employeeId",u.userId) else db.collection("ops_records").whereEqualTo("hubId",u.hubId)', 'val query=if(u==null) null else if(isRegionalRole(u.role)) db.collection("ops_records") else if(isFieldRole(u.role)) db.collection("ops_records").whereEqualTo("employeeId",u.userId) else db.collection("ops_records").whereEqualTo("hubId",u.hubId)')
s = s.replace('Text("Cloud sync: accounts and exam assignments sync through Firebase. Checklist records are retained locally; enable the Firestore checklist sync step described in README before using across devices."', 'Text("Cloud sync: accounts and exam assignments sync through Firebase. Checklist records are retained locally; cross-device checklist sync is not yet complete."')

for old in ('role=="REGIONAL"', 'role=="HUB"', 'role=="EMPLOYEE"', 'role!="EMPLOYEE"'):
    if old in s:
        raise SystemExit("Legacy role comparison remains in MainActivity: " + old)
if "Local account migrated to Firebase" in s:
    raise SystemExit("Unsafe local account migration text remains")
main.write_text(s)

g = gradle.read_text().replace('versionCode = 4', 'versionCode = 5').replace('versionName = "3.3.0"', 'versionName = "3.3.1"')
gradle.write_text(g)

rules.write_text("""rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    function signedIn() { return request.auth != null; }
    function profile() { return get(/databases/$(database)/documents/users/$(request.auth.uid)).data; }
    function activeUser() { return signedIn() && exists(/databases/$(database)/documents/users/$(request.auth.uid)) && profile().active == true; }
    function regional() { return activeUser() && profile().role == 'REGIONAL'; }
    function hubManager() { return activeUser() && profile().role in ['HOM', 'SPOC', 'HUB']; }
    function fieldUser() { return activeUser() && profile().role in ['VCO', 'SYSTEM_OPERATOR', 'EMPLOYEE']; }
    function sameHub(hub) { return activeUser() && profile().hubId == hub; }
    function canManageFieldRole(role) { return role in ['VCO', 'SYSTEM_OPERATOR', 'EMPLOYEE']; }

    match /app_config/{docId} {
      allow read, write: if false;
    }
    match /users/{uid} {
      allow read: if activeUser() && (request.auth.uid == uid || regional() || (hubManager() && resource.data.hubId == profile().hubId));
      allow create: if regional()
        || (activeUser() && profile().role in ['HOM', 'HUB'] && request.resource.data.hubId == profile().hubId && request.resource.data.role in ['SPOC', 'VCO', 'SYSTEM_OPERATOR'])
        || (activeUser() && profile().role == 'SPOC' && request.resource.data.hubId == profile().hubId && canManageFieldRole(request.resource.data.role));
      allow update: if regional()
        || (activeUser() && profile().role in ['HOM', 'HUB'] && resource.data.hubId == profile().hubId && request.resource.data.hubId == profile().hubId)
        || (activeUser() && profile().role == 'SPOC' && resource.data.hubId == profile().hubId && request.resource.data.hubId == profile().hubId && canManageFieldRole(resource.data.role) && canManageFieldRole(request.resource.data.role));
      allow delete: if regional()
        || (activeUser() && profile().role in ['HOM', 'HUB'] && resource.data.hubId == profile().hubId)
        || (activeUser() && profile().role == 'SPOC' && resource.data.hubId == profile().hubId && canManageFieldRole(resource.data.role));
    }
    match /accounts/{accountId} {
      allow read: if activeUser() && (regional() || sameHub(resource.data.hubId) || resource.data.userId == profile().userId);
      allow create, update: if regional()
        || (activeUser() && profile().role in ['HOM', 'HUB'] && request.resource.data.hubId == profile().hubId)
        || (activeUser() && profile().role == 'SPOC' && request.resource.data.hubId == profile().hubId && canManageFieldRole(request.resource.data.role));
      allow delete: if regional()
        || (activeUser() && profile().role in ['HOM', 'HUB'] && resource.data.hubId == profile().hubId)
        || (activeUser() && profile().role == 'SPOC' && resource.data.hubId == profile().hubId && canManageFieldRole(resource.data.role));
    }
    match /exams/{examId} {
      allow read: if activeUser() && (regional() || sameHub(resource.data.hubId) || resource.data.employeeId == profile().userId);
      allow create, update: if regional() || (hubManager() && request.resource.data.hubId == profile().hubId);
      allow delete: if regional() || (hubManager() && resource.data.hubId == profile().hubId);
    }
    match /ops_records/{recordId} {
      allow read: if activeUser() && (regional() || sameHub(resource.data.hubId) || resource.data.employeeId == profile().userId);
      allow create, update: if regional()
        || (hubManager() && request.resource.data.hubId == profile().hubId)
        || (fieldUser() && request.resource.data.employeeId == profile().userId && request.resource.data.hubId == profile().hubId);
      allow delete: if regional() || (hubManager() && resource.data.hubId == profile().hubId);
    }
  }
}
""")
print("3.3.1 source patch applied:", project)
