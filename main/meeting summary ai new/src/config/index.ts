import 'dotenv/config';

export const config = {
  openaiApiKey: process.env.OPENAI_API_KEY ?? '',
  port: parseInt(process.env.PORT ?? '3000', 10),
  dbPath: './data/dev.db',
  uploadsDir: './uploads',
};
