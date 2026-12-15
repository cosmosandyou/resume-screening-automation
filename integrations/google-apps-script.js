// Set SPREADSHEET_ID, NOTIFY_EMAIL and WORKFLOW_SECRET in Script Properties.
function doPost(e) {
  try {
    const config = PropertiesService.getScriptProperties();
    const input = JSON.parse(e.postData.contents);
    const secret = config.getProperty('WORKFLOW_SECRET');
    if (!secret || input.secret !== secret) throw new Error('Unauthorized');
    const result = input.screening;
    const sheet = SpreadsheetApp.openById(config.getProperty('SPREADSHEET_ID')).getSheets()[0];
    sheet.appendRow([result.occurred_at, result.candidate_name, result.score, result.recommendation, JSON.stringify(result.matched_required_skills || []), JSON.stringify(result.flags || [])]);
    MailApp.sendEmail(config.getProperty('NOTIFY_EMAIL'), 'Resume screening completed', 'A screening result is available in your spreadsheet.');
    return ContentService.createTextOutput(JSON.stringify({ok:true})).setMimeType(ContentService.MimeType.JSON);
  } catch (error) {
    return ContentService.createTextOutput(JSON.stringify({ok:false})).setMimeType(ContentService.MimeType.JSON);
  }
}
