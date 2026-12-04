class AppConfig {
  const AppConfig({this.baseUrl = const String.fromEnvironment('API_BASE_URL', defaultValue: 'https://api-production-b1075.up.railway.app')});

  final String baseUrl;
}
