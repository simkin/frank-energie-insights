"""Build custom_components/frank_energie_insights/operations.json from the interface descriptions in
/root/frank-re/notes/operations (API operation signatures, for interoperability).
Excluded on purpose: login/token/password/e-mail/phone/address changes, push tokens, legal consent,
subscription ending, help/feedback tracking."""
import json, os, re, glob
SRC = '/root/frank-re/notes/operations'
EXCLUDE = {
    'Login', 'Logout', 'RenewToken', 'CreatePassword', 'UpdatePassword', 'RequestResetPassword', 'CheckResetPasswordToken',
    'RequestEmailChange', 'UpdatePhoneNumber', 'UpdateMailingAddress', 'AddPushNotificationToken', 'RemovePushNotificationToken',
    'ReportPushNotificationPermission', 'TermsAccept', 'SubscriptionEndSubscription', 'SubscriptionConfirmSubscription',
    'HelpSearchTrackEvent', 'HelpSearchOpenSuggestedArticle', 'UserLogAppActivity', 'SubmitFeedback', 'IntrospectionQuery',
    'UserUpsertInviteLink', 'PendingEmailChange', 'UpdateUserSettings',
}
frags = {}
for p in glob.glob(SRC + '/_fragment_*.graphql'):
    frags[os.path.basename(p)[10:-8]] = open(p).read().strip()
def squash(t): return re.sub(r'\s+', ' ', t).strip()
out = {}
for p in sorted(glob.glob(SRC + '/*.graphql')):
    name = os.path.basename(p)[:-8]
    if name.startswith('_') or name in EXCLUDE: continue
    doc = open(p).read().strip()
    m = re.match(r'(query|mutation|subscription)\s+(\w+)', doc)
    if not m: continue
    for f in sorted(set(re.findall(r'\.\.\.(\w+)', doc))):
        if f in frags: doc += '\n' + frags[f]
    head = doc.split('{', 1)[0]
    vars_ = dict(re.findall(r'\$(\w+):\s*([\[\]\w!]+)', head))
    out[name] = {'type': m.group(1), 'variables': vars_, 'document': squash(doc)}
json.dump(out, open('/root/frank-energie-insights/custom_components/frank_energie_insights/operations.json', 'w'), indent=0, ensure_ascii=False, sort_keys=True)
print(len(out), 'operations;', sum(1 for v in out.values() if v['type'] == 'mutation'), 'mutations')
