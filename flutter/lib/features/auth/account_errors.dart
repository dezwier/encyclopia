import 'package:lfd_account/lfd_account.dart';

import '../../core/networking/api_exception.dart';

/// One readable line for any failure from sign-in or the account tab.
String accountErrorMessage(Object error) {
  if (error is AccountException) return error.message;
  if (error is ApiException) return error.message;
  return 'Something went wrong. Try again.';
}
