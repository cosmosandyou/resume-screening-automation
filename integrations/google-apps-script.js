// Set SPREADSHEET_ID, NOTIFY_EMAIL and WORKFLOW_SECRET in Script Properties.
function doPost(e) {
  const lock = LockService.getScriptLock();
  try {
    lock.waitLock(20000);
    const config = PropertiesService.getScriptProperties();
    const input = JSON.parse(e.postData.contents);
    const secret = config.getProperty('WORKFLOW_SECRET');
    if (!secret || input.secret !== secret) throw new Error('Unauthorized');
    const result = input.screening;
    const sheet = SpreadsheetApp.openById(config.getProperty('SPREADSHEET_ID')).getSheets()[0];
    if (!result || !result.event_id) throw new Error('Missing event ID');
    const ids = sheet.getLastRow() > 1 ? sheet.getRange(2, 1, sheet.getLastRow() - 1, 1).getValues() : [];
    const index = ids.findIndex(row => row[0] === result.event_id);
    let rowNumber = index < 0 ? 0 : index + 2;
    if (!rowNumber) {
      const safe = value => typeof value === 'string' && /^[=+\-@]/.test(value) ? "'" + value : value;
      sheet.appendRow([result.event_id, result.occurred_at, safe(result.candidate_name), result.score, safe(result.recommendation), safe(JSON.stringify(result.matched_required_skills || [])), safe(JSON.stringify(result.flags || [])), 'pending']);
      rowNumber = sheet.getLastRow();
    }
    if (sheet.getRange(rowNumber, 8).getValue() !== 'sent') {
      MailApp.sendEmail(config.getProperty('NOTIFY_EMAIL'), 'Resume screening completed', 'A screening result is available in your spreadsheet.');
      sheet.getRange(rowNumber, 8).setValue('sent');
      SpreadsheetApp.flush();
    }
    return ContentService.createTextOutput(JSON.stringify({ok:true})).setMimeType(ContentService.MimeType.JSON);
  } catch (error) {
    return ContentService.createTextOutput(JSON.stringify({ok:false})).setMimeType(ContentService.MimeType.JSON);
  } finally {
    if (lock.hasLock()) lock.releaseLock();
  }
}
